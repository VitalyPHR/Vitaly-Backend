import boto3
from botocore.client import Config
from django.conf import settings
from storages.backends.s3boto3 import S3Boto3Storage


class MinioPublicStorage(S3Boto3Storage):
    """
    Storage que:
    - usa o endpoint INTERNO (AWS_S3_ENDPOINT_URL) para upload, leitura,
      exists(), delete() etc. — tudo o que o backend faz dentro do Docker.
    - assina URLs de download com um client boto3 separado apontando pro
      endpoint EXTERNO (AWS_S3_EXTERNAL_ENDPOINT_URL) — que é o host que
      o navegador consegue resolver.

    Importante: NÃO mexemos em `self.endpoint_url` nem em `self.connection`.
    O client de assinatura é independente e cacheado em atributo próprio.
    """

    _external_signing_client = None

    def _get_signing_client(self):
        if self._external_signing_client is not None:
            return self._external_signing_client

        external = getattr(settings, 'AWS_S3_EXTERNAL_ENDPOINT_URL', None)
        if not external:
            return None

        self._external_signing_client = boto3.client(
            's3',
            endpoint_url=external,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME,
            config=Config(signature_version='s3v4'),
        )
        return self._external_signing_client

    def url(self, name, parameters=None, expire=None, http_method=None):
        client = self._get_signing_client()
        if client is None:
            return super().url(name, parameters, expire, http_method)

        params = parameters.copy() if parameters else {}
        if expire is None:
            expire = self.querystring_expire

        params['Bucket'] = self.bucket_name
        params['Key'] = name

        if self.querystring_auth:
            return client.generate_presigned_url(
                'get_object',
                Params=params,
                ExpiresIn=expire,
                HttpMethod=http_method or 'GET',
            )

        # Sem querystring_auth, delega pro comportamento padrão
        return super().url(name, parameters, expire, http_method)