# saas_backup_aws

Sauvegardes des instances SaaS vers AWS S3 (dump DB + filestore) via RPC `backup`, avec chiffrement SSE-S3, rétention des N dernières sauvegardes et backups automatiques.

## Installation

- Ajouter l’addon au `addons_path`.
- Installer l’externe `boto3` (requirements global Odoo).
- Installer le module depuis les Apps.

## Configuration

Menu Paramètres > AWS S3 Backups : renseigner clés, bucket, région, préfixe, rétention, activer l’auto backup si besoin. Bouton "Test S3" pour vérifier l’accès bucket.

## Utilisation

- Bouton "Backup S3" dans une instance pour déclencher un backup manuel.
- Smartbutton "Backups" pour consulter l’historique.
- Cron horaire déclenche les backups automatiques selon l’intervalle configuré.

## Fonctionnement

Le manager envoie à l'instance une URL S3 pré-signée ; l'instance génère l'archive dans un fichier temporaire puis l'envoie directement à S3. Les clés AWS restent sur le manager.

- Le serveur Odoo des instances doit avoir cette version du module et un accès HTTPS sortant vers `s3.<region>.amazonaws.com`. Redémarrer Odoo après la mise à jour du code.
- Avec une ancienne version côté instance, l'archive revient dans la réponse HTTP : seules les petites bases passent (Odoo coupe une réponse non transmise en 2 s, `ODOO_HTTP_SOCKET_TIMEOUT`).
- Limites : 5 Go par archive (envoi S3 en une fois) ; dump + envoi doivent tenir dans `limit_time_real`, les délais du proxy et les 600 s du manager.
