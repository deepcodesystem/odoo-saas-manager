import base64
import tempfile

import requests

from odoo.service import db

_original_dispatch = db.dispatch


def _upload(stream, upload):
    """Envoie l'archive vers l'URL S3 pré-signée, par morceaux.

    Les erreurs ne contiennent jamais l'URL : sa signature donne accès au bucket.
    """
    try:
        resp = requests.put(
            upload['url'], data=stream, headers=upload.get('headers'), timeout=(30, 600))
    except requests.exceptions.RequestException as exc:
        raise Exception("S3 upload failed: %s" % type(exc).__name__) from None
    if not resp.ok:
        raise Exception("S3 upload failed: HTTP %s %s" % (resp.status_code, resp.text[:500]))


def _backup_rpc(params):
    # params: [master_pwd, db_name, backup_format?, upload?]
    # upload: {'url': URL PUT pré-signée, 'headers': {...}}
    passwd, db_name = params[0], params[1]
    backup_format = params[2] if len(params) > 2 else 'zip'
    upload = params[3] if len(params) > 3 else None
    db.check_super(passwd)
    # Fichier temporaire et non mémoire : l'archive peut dépasser limit_memory_hard
    with tempfile.TemporaryFile() as stream:
        db.dump_db(db_name, stream, backup_format=backup_format)
        size = stream.seek(0, 2)
        stream.seek(0)
        if upload:
            _upload(stream, upload)
            return {'size': size}
        # Ancien format, limité aux petites bases : Odoo coupe la connexion si
        # la réponse n'est pas transmise en 2 s (ODOO_HTTP_SOCKET_TIMEOUT)
        return base64.b64encode(stream.read()).decode()


def dispatch(method, params):
    if method == 'backup':
        return _backup_rpc(params)
    return _original_dispatch(method, params)


# monkey-patch
db.dispatch = dispatch
