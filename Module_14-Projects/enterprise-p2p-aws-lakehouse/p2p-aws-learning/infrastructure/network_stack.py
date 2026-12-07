from aws_cdk import (
    Stack,
    CfnOutput,
    Tags,
    aws_ec2 as ec2
)

from constructs import Construct

class NetworkStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(
            scope,
            construct_id,
            **kwargs
        )

        #1. Create the project VPC

        self.vpc = ec2.Vpc(
            self,
            "P2PVpc",
            ip_addresses=ec2.IpAddresses.cidr(
                "10.20.0.0/16"
            ),
            max_azs = 2,
            nat_gateways=0,
            enable_dns_support=True,
            enable_dns_hostnames=True,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Isolated",
                    subnet_type=(
                        ec2.SubnetType.PRIVATE_ISOLATED
                    ),
                    cidr_mask=24
                )
            ]
        )

        # 2. PostgreSQL security group

        self.postgres_sg = ec2.SecurityGroup(
            self,
            "PostgresSecurityGroup",
            vpc=self.vpc,
            description="P2P PostgreSQL source",
            allow_all_outbound=False
        )

        # 3. DMS Security group

        self.dms_sg = ec2.SecurityGroup(
            self,
            "DMSSecurityGroup",
            vpc=self.vpc,
            description="P2P DMS replication",
            allow_all_outbound=False
        )

        # 4. Allow DMS to connect to PostgreSQL

        self.postgres_sg.add_ingress_rule(
            self.dms_sg,
            ec2.Port.tcp(5432),
            "Allow PostgreSQL from DMS"
        )

        # 5. Create S3 Gateway Endpoint

        self.s3_endpoint = (
            self.vpc.add_gateway_endpoint(
                "S3GatewayEndpoint",
                service=(
                    ec2.GatewayVpcEndpointAwsService.S3
                ),
                subnets=[
                    ec2.SubnetSelection(
                        subnet_type=(
                            ec2.SubnetType.PRIVATE_ISOLATED
                        )
                    )
                ]
            )
        )


        # Allow outbound HTTPS to S3

        s3_prefix_list_id = (
            self.node.try_get_context("s3PrefixListId")
        )

        if not s3_prefix_list_id:
            raise ValueError(
                "S3 prefix list ID is required"
            )

        self.postgres_sg.add_egress_rule(
            ec2.Peer.prefix_list(s3_prefix_list_id),
            ec2.Port.tcp(443),
            "Allow PostgreSQL host to access S3"
        )

        # Security group for interface endpoints
        
        self.endpoint_sg = ec2.SecurityGroup(
            self,
            "EndpointSecurityGroup",
            vpc=self.vpc,
            description="Private AWS service endpoint",
            allow_all_outbound=False
        )

        # EC2 can initiate HTTPS connecttions to the interface endpoints

        self.postgres_sg.add_egress_rule(
            self.endpoint_sg,
            ec2.Port.tcp(443),
            "Connect to private AWS endpoints"
        )

        self.endpoint_sg.add_ingress_rule(
            self.postgres_sg,
            ec2.Port.tcp(443),
            "Allow PostgreSQL host HTTPS"
        )

        # Select one isolated subnet to reduce cost

        endpoint_subnets = ec2.SubnetSelection(
            subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
            one_per_az=True,
            availability_zones=[
                self.vpc.availability_zones[0]
            ]
        )

        # Systems Manager endpoint

        self.vpc.add_interface_endpoint(
            "SSMEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.SSM,
            subnets=endpoint_subnets,
            security_groups=[self.endpoint_sg],
            private_dns_enabled=True,
            open=False
        )

        # Systems Manager messaging endpoint

        self.vpc.add_interface_endpoint(
            "SSMMessageEndpoint",
            service=(
                ec2.InterfaceVpcEndpointAwsService.SSM_MESSAGES
            ),
            subnets=endpoint_subnets,
            security_groups=[self.endpoint_sg],
            private_dns_enabled=True,
            open=False
        )

        # 6. Project identification

        Tags.of(self).add("Project", "P2P")
        Tags.of(self).add("Environment", "dev")

        # 7. Cloudformation outputs

        CfnOutput(
            self,
            "VpcId",
            value=self.vpc.vpc_id
        )

        CfnOutput(
            self,
            "PostgresSecurityGroupId",
            value=self.postgres_sg.security_group_id
        )

        CfnOutput(
            self,
            "DMSSecurityGroupId",
            value=self.dms_sg.security_group_id
        )