"""Bucket privado com os textos das normas (prefixos `inteiro/` e `artigos/`)."""

import aws_cdk as cdk
from aws_cdk import aws_s3 as s3
from constructs import Construct


class CorpusStack(cdk.Stack):
    def __init__(self, scope: Construct, id: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        self.bucket = s3.Bucket(
            self,
            "Corpus",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            # O corpus se refaz com os scripts; bucket com objetos travaria o `cdk destroy`.
            removal_policy=cdk.RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        cdk.CfnOutput(self, "BucketCorpus", value=self.bucket.bucket_name)
