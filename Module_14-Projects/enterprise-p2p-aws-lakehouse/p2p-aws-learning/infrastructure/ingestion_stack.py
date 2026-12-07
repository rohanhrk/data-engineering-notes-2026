import os
import json

from dotenv import load_dotenv
from pathlib import Path

from aws_cdk import (
    Stack,
    Tags,
    CfnOutput,
    Duration,
    RemovalPolicy,
    aws_ec2 as ec2,
    aws_rds as rds,
    aws_iam as iam,
    aws_dms as dms,
    aws_secretsmanager as secretsmanager
)

from constructs import Construct


class IngestionStack(Stack):

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        **kwargs
    ):

        super().__init__(
            scope,
            construct_id,
            **kwargs
        )

        # 1. Create VPC

        self.vpc = ec2.Vpc(
            self,
            "P2PVpc",
            ip_addresses=ec2.IpAddresses.cidr(
                "10.20.0.0/16"
            ),
            max_azs=2,
            nat_gateways=0,
            enable_dns_support=True,
            enable_dns_hostnames=True,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Isolated",
                    subnet_type=(
                        ec2.SubnetType.PRIVATE_ISOLATED
                    ),
                    cidr_mask=24
                )
            ]
        )

        # 2. RDS security group

        self.rds_sg = ec2.SecurityGroup(
            self,
            "RDSSecurityGroup",
            vpc=self.vpc,
            description="Private PostgreSQL database",
            allow_all_outbound=False
        )

        # 3. DMS security group

        self.dms_sg = ec2.SecurityGroup(
            self,
            "DMSSecurityGroup",
            vpc=self.vpc,
            description="DMS replication",
            allow_all_outbound=False
        )

        # 4. Management EC2 security group

        self.management_sg = ec2.SecurityGroup(
            self,
            "ManagementSecurityGroup",
            vpc=self.vpc,
            description="Secure RDS administration",
            allow_all_outbound=False
        )

        # 5. DMS to RDS connectivity

        self.dms_sg.add_egress_rule(
            self.rds_sg,
            ec2.Port.tcp(5432),
            "DMS connects to RDS"
        )

        self.rds_sg.add_ingress_rule(
            self.dms_sg,
            ec2.Port.tcp(5432),
            "Allow DMS database access"
        )

        # 6. Management EC2 to RDS

        self.management_sg.add_egress_rule(
            self.rds_sg,
            ec2.Port.tcp(5432),
            "Management connects to RDS"
        )

        self.rds_sg.add_ingress_rule(
            self.management_sg,
            ec2.Port.tcp(5432),
            "Allow database administration"
        )

        # 7. Management EC2 to SSM

        self.management_sg.add_egress_rule(
            ec2.Peer.any_ipv4(),
            ec2.Port.tcp(443),
            "Outbound HTTPS for SSM"
        )


        # 8. PostgreSQL database engine

        self.db_engine = rds.DatabaseInstanceEngine.postgres(
            version=rds.PostgresEngineVersion.of(
                "17.12",
                "17"
            )
        )

        # 9. PostgreSQL parameter group

        self.db_parameter_group = rds.ParameterGroup(
            self,
            "PostgresParameterGroup",
            name="p2p-dev-postgres-params",
            engine=self.db_engine,
            description="PostgreSQL configuration for DMS CDC",
            parameters={
                "rds.logical_replication": "1",
                "rds.force_ssl": "1"
            }
        )


        # 10. Create private RDS PostgreSQL

        self.database = rds.DatabaseInstance(
            self,
            "P2PPostgresDatabase",

            instance_identifier="p2p-dev-postgres",

            engine=self.db_engine,

            instance_type=ec2.InstanceType(
                "t4g.micro"
            ),

            vpc=self.vpc,

            vpc_subnets=ec2.SubnetSelection(
                subnet_type=(
                    ec2.SubnetType.PRIVATE_ISOLATED
                )
            ),

            security_groups=[self.rds_sg],

            database_name="p2p_learning",

            port=5432,

            credentials=rds.Credentials.from_generated_secret(
                "p2p_admin"
            ),

            parameter_group=self.db_parameter_group,

            allocated_storage=20,

            storage_type=rds.StorageType.GP3,

            storage_encrypted=True,

            publicly_accessible=False,

            multi_az=False,

            backup_retention=Duration.days(7),

            deletion_protection=True,

            removal_policy=RemovalPolicy.SNAPSHOT,

            auto_minor_version_upgrade=False
        )


        # 11. Management EC2 IAM role

        self.management_role = iam.Role(
            self,

            "ManagementInstanceRole",

            role_name="p2p-dev-management-role",

            assumed_by=iam.ServicePrincipal(
                "ec2.amazonaws.com"
            ),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AmazonSSMManagedInstanceCore"
                )
            ]
        )


        # 12. Management EC2 instance

        self.management_instance = ec2.Instance(
            self,
            "ManagementInstance",

            vpc=self.vpc,

            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PUBLIC
            ),

            instance_type=ec2.InstanceType(
                "t3.micro"
            ),

            machine_image=(
                ec2.MachineImage.latest_amazon_linux2023()
            ),

            security_group=self.management_sg,

            role=self.management_role,

            associate_public_ip_address=True,

            require_imdsv2=True,

            block_devices=[
                ec2.BlockDevice(
                    device_name="/dev/xvda",
                    volume=ec2.BlockDeviceVolume.ebs(
                        10,
                        volume_type=(
                            ec2.EbsDeviceVolumeType.GP3
                        ),
                        encrypted=True,
                        delete_on_termination=True
                    )
                )
            ]
        )


        # 13. S3 Gateway Endpoint

        self.s3_endpoint = self.vpc.add_gateway_endpoint(
            "S3GatewayEndpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3,
            subnets=[
                ec2.SubnetSelection(
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
                )
            ]
        )


        # 14. Allow DMS outbound HTTPS to S3

        s3_prefix_list_id = self.node.try_get_context(
            "s3PrefixListId"
        )

        if not s3_prefix_list_id:
            raise ValueError(
                "S3 prefix list ID is required"
            )

        self.dms_sg.add_egress_rule(
            ec2.Peer.prefix_list(s3_prefix_list_id),
            ec2.Port.tcp(443),
            "Allow DMS to access S3"
        )

        # 15. Secrets Manager endpoint security group

        self.endpoint_sg = ec2.SecurityGroup(
            self,
            "EndpointSecurityGroup",
            vpc=self.vpc,
            description="Private Secrets Manager access",
            allow_all_outbound=False
        )

        # Allow DMS to initiate HTTPS connections

        self.dms_sg.add_egress_rule(
            self.endpoint_sg,
            ec2.Port.tcp(443),
            "DMS connects to Secrets Manager"
        )

        self.endpoint_sg.add_ingress_rule(
            self.dms_sg,
            ec2.Port.tcp(443),
            "Allow DMS HTTPS connections"
        )


        # 16. Secrets Manager interface endpoint

        self.secrets_endpoint = self.vpc.add_interface_endpoint(
            "SecretsManagerEndpoint",
            service=(
                ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER
            ),
            subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                availability_zones=[
                    self.vpc.availability_zones[0]
                ]
            ),
            security_groups=[self.endpoint_sg],
            private_dns_enabled=True,
            open=False
        )


        # 17. DMS VPC management role

        self.dms_vpc_role = iam.Role(
            self,
            "DMSVpcRole",

            role_name="dms-vpc-role",

            assumed_by=iam.ServicePrincipal(
                "dms.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "aws:SourceAccount": self.account
                    }
                }
            ),

            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonDMSVPCManagementRole"
                )
            ]
        )


        # 18. DMS CloudWatch logging role

        self.dms_logs_role = iam.Role(
            self,
            "DMSCloudWatchLogsRole",

            role_name="dms-cloudwatch-logs-role",

            assumed_by=iam.ServicePrincipal(
                "dms.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "aws:SourceAccount": self.account
                    }
                }
            ),

            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonDMSCloudWatchLogsRole"
                )
            ]
        )


        # 19. DMS replication subnet group

        self.dms_subnet_group = dms.CfnReplicationSubnetGroup(
            self,
            "DMSSubnetGroup",

            replication_subnet_group_identifier="p2p-dev-dms-subnets",

            replication_subnet_group_description=(
                "Private subnets for P2P DMS replication"
            ),

            subnet_ids=[
                subnet.subnet_id
                for subnet in self.vpc.isolated_subnets
            ]
        )

        self.dms_subnet_group.node.add_dependency(
            self.dms_vpc_role
        )



        # 20. DMS replication instance

        self.dms_instance = dms.CfnReplicationInstance(
            self,
            "DMSReplicationInstance",

            replication_instance_identifier="p2p-dev-dms",

            replication_instance_class="dms.t3.small",

            engine_version="3.6.1",

            allocated_storage=50,

            replication_subnet_group_identifier=(
                self.dms_subnet_group.ref
            ),

            vpc_security_group_ids=[
                self.dms_sg.security_group_id
            ],

            availability_zone=self.vpc.availability_zones[0],

            publicly_accessible=False,

            multi_az=False,

            auto_minor_version_upgrade=False,

            allow_major_version_upgrade=False
        )

        # Explicit resource dependencies

        self.dms_instance.node.add_dependency(
            self.dms_vpc_role,
            self.dms_logs_role,
            self.s3_endpoint,
            self.secrets_endpoint
        )


        # 21. Existing storage configuration

        load_dotenv(
            Path(__file__).resolve().parents[1] / ".env"
        )

        bucket_name = os.environ["P2P_S3_BUCKET"]
        kms_key_arn = os.environ["P2P_KMS_KEY_ARN"]

        bucket_arn = f"arn:aws:s3:::{bucket_name}"
        landing_arn = f"{bucket_arn}/landing/*"


        # 22. DMS S3 access role

        # Permissions boundary for custom DMS roles

        self.dms_role_boundary = (
            iam.ManagedPolicy.from_managed_policy_arn(
                self,
                "DMSRoleBoundary",
                f"arn:aws:iam::{self.account}:policy/"
                "P2PIngestionRoleBoundary"
            )
        )

        self.dms_s3_role = iam.Role(
            self,
            "DMSS3AccessRole",

            permissions_boundary=self.dms_role_boundary,

            role_name="p2p-dev-dms-s3-role",

            assumed_by=iam.ServicePrincipal(
                "dms.amazonaws.com"
            )
        )

        self.dms_s3_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "s3:PutObject",
                    "s3:DeleteObject",
                    "s3:PutObjectTagging"
                ],
                resources=[landing_arn]
            )
        )

        self.dms_s3_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucket"],
                resources=[bucket_arn]
            )
        )


        # 23. KMS access for encrypted S3 objects

        self.dms_s3_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "kms:GenerateDataKey",
                    "kms:Decrypt"
                ],
                resources=[kms_key_arn],

                conditions={
                    "StringEquals": {
                        "kms:ViaService": (
                            "s3.ap-south-1.amazonaws.com"
                        )
                    },
                    "StringLike": {
                        "kms:EncryptionContext:aws:s3:arn": [
                            bucket_arn,
                            landing_arn
                        ]
                    }
                }
            )
        )


        # 24. PostgreSQL replication secret

        self.dms_source_secret = secretsmanager.Secret(
            self,
            "DMSSourceSecret",
            
            secret_name="p2p/dev/dms/postgres",

            generate_secret_string=(
                secretsmanager.SecretStringGenerator(
                    secret_string_template=json.dumps({
                        "username": "p2p_replication",
                        "host": (
                            self.database.db_instance_endpoint_address
                        ),
                        "port": 5432
                    }),

                    generate_string_key="password",
                    password_length=32,
                    exclude_punctuation=True
                )
            )
        )


        # 25. DMS Secrets Manager access role

        self.dms_secrets_role = iam.Role(
            self,
            "DMSSecretsAccessRole",
            permissions_boundary=self.dms_role_boundary,
            role_name="p2p-dev-dms-secrets-role",

            assumed_by=iam.ServicePrincipal(
                "dms.ap-south-1.amazonaws.com"
            )
        )

        self.dms_secrets_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "secretsmanager:GetSecretValue"
                ],
                resources=[
                    self.dms_source_secret.secret_arn
                ]
            )
        )


        # 23. Project identification

        Tags.of(self).add("Project", "P2P")
        Tags.of(self).add("Environment", "dev")

        CfnOutput(
            self,
            "VpcId",
            value=self.vpc.vpc_id
        )

        CfnOutput(
            self,
            "DatabaseEndpoint",
            value=self.database.db_instance_endpoint_address
        )

        CfnOutput(
            self,
            "DatabasePort",
            value=self.database.db_instance_endpoint_port
        )

        if self.database.secret:
            CfnOutput(
                self,
                "DatabaseSecretArn",
                value=self.database.secret.secret_arn
            )

        CfnOutput(
            self,
            "ManagementInstanceId",
            value=self.management_instance.instance_id
        )

        CfnOutput(
            self,
            "DMSReplicationInstanceArn",
            value=self.dms_instance.ref
        )

        CfnOutput(
            self,
            "DMSReplicationSubnetGroup",
            value=self.dms_subnet_group.ref
        )

        CfnOutput(
            self,
            "DMSS3RoleArn",
            value=self.dms_s3_role.role_arn
        )

        CfnOutput(
            self,
            "DMSSecretsRoleArn",
            value=self.dms_secrets_role.role_arn
        )

        CfnOutput(
            self,
            "DMSSourceSecretArn",
            value=self.dms_source_secret.secret_arn
        )