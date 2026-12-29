import base64
from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.saas_backup_aws.services import db_backup_patch

RECORD = 'odoo.addons.saas_backup_aws.models.backup_record'


@tagged('post_install', '-at_install')
class TestBackup(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ICP = cls.env['ir.config_parameter'].sudo()
        for name, value in {
            's3_access_key_id': 'key', 's3_secret_access_key': 'secret',
            's3_region_name': 'eu-west-3', 's3_bucket_name': 'bucket',
        }.items():
            ICP.set_param(f'saas_backup_aws.{name}', value)
        cls.record = MagicMock()
        cls.record.instance_id.database_name = 'client1'
        cls.record.instance_id.server_id.server_url = 'https://srv.example.com/'
        cls.record.instance_id.server_id.master_password = 'master'

    def _perform(self, **post):
        Service = type(self.env['saas.backup.service'])
        with patch(f'{RECORD}.requests.post', **post) as rpc, \
                patch.object(Service, '_apply_retention'), \
                patch('botocore.client.BaseClient._make_api_call') as s3:
            result = self.env['saas.backup.service'].perform_backup(self.record)
        return result, rpc, s3

    def _response(self, data):
        response = MagicMock()
        response.json.return_value = data
        return response

    def test_direct_upload(self):
        size = 3 * 1024 ** 3
        result, rpc, s3 = self._perform(return_value=self._response({'result': {'size': size}}))
        upload = rpc.call_args.kwargs['json']['params']['args'][3]
        self.assertTrue(upload['url'].startswith('https://s3.eu-west-3.amazonaws.com/bucket/saas_backups/client1/'))
        self.assertNotIn('secret', upload['url'])
        self.assertEqual(result['size'], size)
        s3.assert_not_called()

    def test_instance_not_updated(self):
        archive = base64.b64encode(b'archive').decode()
        result, _rpc, s3 = self._perform(return_value=self._response({'result': archive}))
        self.assertEqual(result['size'], 7)
        self.assertEqual(s3.call_args.args[1]['Body'], b'archive')

    def test_connection_cut(self):
        with self.assertRaisesRegex(UserError, 'client1'):
            self._perform(side_effect=requests.exceptions.ChunkedEncodingError('Response ended prematurely'))

    def test_instance_error_detail(self):
        error = {'message': 'Odoo Server Error', 'data': {'name': 'builtins.MemoryError', 'message': ''}}
        with self.assertRaisesRegex(UserError, 'MemoryError'):
            self._perform(return_value=self._response({'error': error}))

    def test_upload_error_hides_url(self):
        with patch.object(db_backup_patch.requests, 'put', side_effect=requests.exceptions.ConnectionError('https://s3/?X-Amz-Signature=abc')), \
                self.assertRaises(Exception) as caught:
            db_backup_patch._upload(MagicMock(), {'url': 'https://s3/?X-Amz-Signature=abc'})
        self.assertNotIn('Signature', str(caught.exception))
