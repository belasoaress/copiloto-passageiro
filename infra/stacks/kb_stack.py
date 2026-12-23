"""Um índice do S3 Vectors e uma Knowledge Base por forma de cortar o texto.

A config C (rerank) não aparece aqui: ela consulta a KB da B com `rerankingConfiguration`.

Fontes (lidas em 23/12/2026):
- AWS::S3Vectors::VectorBucket e Index, AWS::Bedrock::KnowledgeBase e DataSource:
  https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/
- chaves não filtráveis: https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-setup.html
- papel da KB: https://docs.aws.amazon.com/bedrock/latest/userguide/kb-permissions.html
- permissões do rerank: https://docs.aws.amazon.com/bedrock/latest/userguide/rerank-prereq.html
"""

from dataclasses import dataclass

import aws_cdk as cdk
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3vectors as s3vectors
from constructs import Construct

from infra.stacks.modelos import EMBEDDING, RERANK, arn_modelo

DIMENSOES = 1024

Chunking = bedrock.CfnDataSource.ChunkingConfigurationProperty


@dataclass(frozen=True)
class ConfigKb:
    nome: str
    prefixo: str
    chunking: Chunking
    rerank: bool = False


CONFIGS = (
    ConfigKb(
        nome="A_fixo",
        prefixo="inteiro/",
        chunking=Chunking(
            chunking_strategy="FIXED_SIZE",
            fixed_size_chunking_configuration=(
                bedrock.CfnDataSource.FixedSizeChunkingConfigurationProperty(
                    max_tokens=300, overlap_percentage=20
                )
            ),
        ),
    ),
    ConfigKb(
        nome="B_por_artigo",
        prefixo="artigos/",
        chunking=Chunking(chunking_strategy="NONE"),
        rerank=True,
    ),
)


class KbStack(cdk.Stack):
    def __init__(self, scope: Construct, id: str, *, bucket: s3.IBucket, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        self.vetores = s3vectors.CfnVectorBucket(
            self,
            "Vetores",
            encryption_configuration=s3vectors.CfnVectorBucket.EncryptionConfigurationProperty(
                sse_type="AES256"
            ),
        )
        self.vetores.apply_removal_policy(cdk.RemovalPolicy.DESTROY)
        self.kb_arns = [self._criar_kb(config, bucket) for config in CONFIGS]

    def _criar_kb(self, config: ConfigKb, bucket: s3.IBucket) -> str:
        sufixo = config.nome.replace("_", "")

        indice = s3vectors.CfnIndex(
            self,
            f"Indice{sufixo}",
            vector_bucket_arn=self.vetores.attr_vector_bucket_arn,
            data_type="float32",
            dimension=DIMENSOES,
            distance_metric="cosine",
            # A KB guarda aqui o texto do trecho, que estoura o limite do metadado filtrável.
            metadata_configuration=s3vectors.CfnIndex.MetadataConfigurationProperty(
                non_filterable_metadata_keys=["AMAZON_BEDROCK_TEXT", "AMAZON_BEDROCK_METADATA"]
            ),
        )
        indice.apply_removal_policy(cdk.RemovalPolicy.DESTROY)

        papel = self._criar_papel(config, sufixo, bucket, indice)

        kb = bedrock.CfnKnowledgeBase(
            self,
            f"Kb{sufixo}",
            name=f"copiloto-{config.nome}",
            role_arn=papel.role_arn,
            knowledge_base_configuration=bedrock.CfnKnowledgeBase.KnowledgeBaseConfigurationProperty(
                type="VECTOR",
                vector_knowledge_base_configuration=bedrock.CfnKnowledgeBase.VectorKnowledgeBaseConfigurationProperty(
                    embedding_model_arn=arn_modelo(self, EMBEDDING),
                    embedding_model_configuration=bedrock.CfnKnowledgeBase.EmbeddingModelConfigurationProperty(
                        bedrock_embedding_model_configuration=bedrock.CfnKnowledgeBase.BedrockEmbeddingModelConfigurationProperty(
                            dimensions=DIMENSOES, embedding_data_type="FLOAT32"
                        )
                    ),
                ),
            ),
            storage_configuration=bedrock.CfnKnowledgeBase.StorageConfigurationProperty(
                type="S3_VECTORS",
                s3_vectors_configuration=bedrock.CfnKnowledgeBase.S3VectorsConfigurationProperty(
                    index_arn=indice.attr_index_arn
                ),
            ),
        )
        # A política é um recurso à parte: sem isto a KB nasceria antes da permissão e, no
        # destroy, a permissão sumiria antes de a KB apagar os vetores.
        kb.node.add_dependency(papel.node.find_child("DefaultPolicy"))

        fonte = bedrock.CfnDataSource(
            self,
            f"Fonte{sufixo}",
            name=f"copiloto-{config.nome}",
            knowledge_base_id=kb.attr_knowledge_base_id,
            data_deletion_policy="DELETE",
            data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
                type="S3",
                s3_configuration=bedrock.CfnDataSource.S3DataSourceConfigurationProperty(
                    bucket_arn=bucket.bucket_arn, inclusion_prefixes=[config.prefixo]
                ),
            ),
            vector_ingestion_configuration=bedrock.CfnDataSource.VectorIngestionConfigurationProperty(
                chunking_configuration=config.chunking
            ),
        )

        cdk.CfnOutput(self, f"KbId{sufixo}", value=kb.attr_knowledge_base_id)
        cdk.CfnOutput(self, f"FonteId{sufixo}", value=fonte.attr_data_source_id)
        return kb.attr_knowledge_base_arn

    def _criar_papel(
        self, config: ConfigKb, sufixo: str, bucket: s3.IBucket, indice: s3vectors.CfnIndex
    ) -> iam.Role:
        mesma_conta = {"StringEquals": {"aws:ResourceAccount": self.account}}
        modelos = [EMBEDDING, RERANK] if config.rerank else [EMBEDDING]

        papel = iam.Role(
            self,
            f"Papel{sufixo}",
            assumed_by=iam.ServicePrincipal(
                "bedrock.amazonaws.com",
                conditions={
                    "StringEquals": {"aws:SourceAccount": self.account},
                    "ArnLike": {
                        "aws:SourceArn": self.format_arn(
                            service="bedrock", resource="knowledge-base", resource_name="*"
                        )
                    },
                },
            ),
        )
        papel.add_to_policy(
            iam.PolicyStatement(
                sid="Modelos",
                actions=["bedrock:InvokeModel"],
                resources=[arn_modelo(self, modelo) for modelo in modelos],
            )
        )
        papel.add_to_policy(
            iam.PolicyStatement(
                sid="ListarCorpus",
                actions=["s3:ListBucket"],
                resources=[bucket.bucket_arn],
                conditions=mesma_conta,
            )
        )
        papel.add_to_policy(
            iam.PolicyStatement(
                sid="LerCorpus",
                actions=["s3:GetObject"],
                resources=[bucket.arn_for_objects(f"{config.prefixo}*")],
                conditions=mesma_conta,
            )
        )
        papel.add_to_policy(
            iam.PolicyStatement(
                sid="Vetores",
                actions=[
                    "s3vectors:PutVectors",
                    "s3vectors:GetVectors",
                    "s3vectors:DeleteVectors",
                    "s3vectors:QueryVectors",
                    "s3vectors:GetIndex",
                ],
                resources=[indice.attr_index_arn],
            )
        )
        if config.rerank:
            # No Retrieve com rerank, quem chama o modelo é o papel da KB, não o do usuário.
            # bedrock:Rerank não aceita recurso; o limite real está no InvokeModel acima.
            papel.add_to_policy(
                iam.PolicyStatement(sid="Rerank", actions=["bedrock:Rerank"], resources=["*"])
            )
        return papel
