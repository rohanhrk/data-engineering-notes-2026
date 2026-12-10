param(
    [Parameter(Mandatory = $true)]
    [string]$ReplicationInstanceArn,

    [Parameter(Mandatory = $true)]
    [string]$SourceSecretArn,

    [Parameter(Mandatory = $true)]
    [string]$SecretsAccessRoleArn,

    [Parameter(Mandatory = $true)]
    [string]$S3AccessRoleArn,

    [Parameter(Mandatory = $true)]
    [string]$LandingBucket,

    [Parameter(Mandatory = $true)]
    [string]$LandingPrefix,

    [Parameter(Mandatory = $true)]
    [string]$KmsKeyArn,

    [string]$Profile = "p2p-dev",

    [string]$Region = "ap-south-1"
)

$ErrorActionPreference = "Stop"

$SourceEndpointId = "p2p-dev-postgres-source"
$TargetEndpointId = "p2p-dev-s3-target"

$RepoRoot = Resolve-Path (
    Join-Path $PSScriptRoot "../.."
)

$ConfigDir = Join-Path $RepoRoot "config/dms"

New-Item -ItemType Directory `
    -Force -Path $ConfigDir | Out-Null


# -------------------------------------------------
# 1. Reusable AWS CLI utility
# -------------------------------------------------

function Invoke-AwsJson {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$CliArgs
    )

    $result = & aws @CliArgs `
        --profile $Profile `
        --region $Region `
        --output json `
        --no-cli-pager

    if ($LASTEXITCODE -ne 0) {
        throw "AWS CLI command failed: $($CliArgs[0..1] -join ' ')"
    }

    if ($result) {
        return ($result | ConvertFrom-Json)
    }
}


# -------------------------------------------------
# 2. Validate existing resources
# -------------------------------------------------

Write-Host "`n[1/6] Validating AWS dependencies"

$identity = Invoke-AwsJson -CliArgs @(
    "sts", "get-caller-identity"
)

Write-Host "AWS account: $($identity.Account)"
Write-Host "Region: $Region"

$instanceResult = Invoke-AwsJson -CliArgs @(
    "dms", "describe-replication-instances",
    "--filters",
    "Name=replication-instance-arn,Values=$ReplicationInstanceArn"
)

$instance = $instanceResult.ReplicationInstances |
    Select-Object -First 1

if (-not $instance) {
    throw "Replication instance not found."
}

if ($instance.ReplicationInstanceStatus -ne "available") {
    throw "Replication instance is not available."
}

if ($instance.PubliclyAccessible -ne $false) {
    throw "Security check failed: DMS is public."
}

$secret = Invoke-AwsJson -CliArgs @(
    "secretsmanager", "describe-secret",
    "--secret-id", $SourceSecretArn
)

$encryption = Invoke-AwsJson -CliArgs @(
    "s3api", "get-bucket-encryption",
    "--bucket", $LandingBucket,
    "--expected-bucket-owner", $identity.Account
)

$kmsRule = $encryption.ServerSideEncryptionConfiguration.Rules |
    Where-Object {
        $_.ApplyServerSideEncryptionByDefault.SSEAlgorithm -eq "aws:kms"
    } |
    Select-Object -First 1

if (-not $kmsRule) {
    throw "Expected SSE-KMS bucket encryption was not found."
}

# Validate the configured KMS key without kms:DescribeKey

$actualKeyArn = [string](
    $kmsRule.ApplyServerSideEncryptionByDefault.KMSMasterKeyID
)

$expectedKeyArn = $KmsKeyArn.Trim()

$expectedArnPrefix = "arn:aws:kms:${Region}:$($identity.Account):key/"

if (-not $expectedKeyArn.StartsWith($expectedArnPrefix)) {
    throw "Expected KMS key ARN has an incorrect account or region."
}

if ([string]::IsNullOrWhiteSpace($actualKeyArn)) {
    throw "KMS key identifier missing from S3 encryption configuration."
}

if ($actualKeyArn -cne $expectedKeyArn) {
    throw "Cannot verify that the bucket uses the expected KMS key ARN."
}

Write-Host "S3 SSE-KMS key ARN validation passed." `
    -ForegroundColor Green

$versioning = Invoke-AwsJson -CliArgs @(
    "s3api", "get-bucket-versioning",
    "--bucket", $LandingBucket,
    "--expected-bucket-owner", $identity.Account
)

if ($versioning.Status -ne "Enabled") {
    throw "Expected S3 versioning is not enabled."
}

$LandingPrefix = $LandingPrefix.Trim("/")

if ([string]::IsNullOrWhiteSpace($LandingPrefix)) {
    throw "Landing prefix must not be empty."
}

Write-Host "Existing infrastructure validation passed."


# -------------------------------------------------
# 3. Generate PostgreSQL source configuration
# -------------------------------------------------

Write-Host "`n[2/6] Generating source configuration"

$sourceConfig = @{
    DatabaseName                = "p2p_learning"
    SecretsManagerSecretId      = $SourceSecretArn
    SecretsManagerAccessRoleArn = $SecretsAccessRoleArn
    PluginName                  = "test-decoding"
}

$sourceFile = Join-Path $ConfigDir "source_endpoint.json"

$sourceConfig |
    ConvertTo-Json -Depth 10 |
    Set-Content -Path $sourceFile -Encoding ascii


# -------------------------------------------------
# 4. Generate S3 target configuration
# -------------------------------------------------

Write-Host "`n[3/6] Generating target configuration"

$targetConfig = @{
    BucketName                       = $LandingBucket
    BucketFolder                     = $LandingPrefix
    ExpectedBucketOwner              = $identity.Account
    ServiceAccessRoleArn             = $S3AccessRoleArn
    EncryptionMode                   = "SSE_KMS"
    ServerSideEncryptionKmsKeyId      = $KmsKeyArn
    DataFormat                       = "parquet"
    CompressionType                  = "GZIP"
    ParquetVersion                   = "parquet-1-0"
    IncludeOpForFullLoad              = $true
    CdcInsertsOnly                   = $false
    CdcInsertsAndUpdates             = $false
    TimestampColumnName              = "dms_commit_timestamp"
    UseTaskStartTimeForFullLoadTimestamp = $true
    CdcMaxBatchInterval              = 60
    CdcMinFileSize                   = 1024
    DatePartitionEnabled             = $false
    PreserveTransactions             = $false
    GlueCatalogGeneration            = $false
    ParquetTimestampInMillisecond     = $true
}

$targetFile = Join-Path $ConfigDir "target_endpoint.json"

$targetConfig |
    ConvertTo-Json -Depth 10 |
    Set-Content -Path $targetFile -Encoding ascii


# -------------------------------------------------
# 5. Create or reuse endpoints
# -------------------------------------------------

function Get-DmsEndpoint {
    param(
        [Parameter(Mandatory = $true)]
        [string]$EndpointId
    )

    $result = Invoke-AwsJson -CliArgs @(
        "dms", "describe-endpoints"
    )

    $endpoint = $result.Endpoints |
        Where-Object {
            $_.EndpointIdentifier -eq $EndpointId
        } |
        Select-Object -First 1

    return $endpoint
}

function Ensure-DmsEndpoint {
    param(
        [string]$EndpointId,
        [string]$EndpointType,
        [string]$Engine,
        [string[]]$ExtraArgs
    )

    $endpoint = Get-DmsEndpoint -EndpointId $EndpointId

    if ($endpoint) {
        if (
            $endpoint.EngineName -ne $Engine -or
            $endpoint.EndpointType -ne $EndpointType
        ) {
            throw "Existing endpoint configuration conflict: $EndpointId"
        }

        Write-Host "Reusing endpoint: $EndpointId"
        return $endpoint
    }

    $cliArgs = @(
        "dms", "create-endpoint",
        "--endpoint-identifier", $EndpointId,
        "--resource-identifier", $EndpointId,
        "--endpoint-type", $EndpointType,
        "--engine-name", $Engine
    ) + $ExtraArgs

    $result = Invoke-AwsJson -CliArgs $cliArgs

    Write-Host "Created endpoint: $EndpointId"

    return $result.Endpoint
}

Write-Host "`n[4/6] Creating or reusing endpoints"

$source = Ensure-DmsEndpoint `
    -EndpointId $SourceEndpointId `
    -EndpointType "source" `
    -Engine "postgres" `
    -ExtraArgs @(
        "--ssl-mode", "require",
        "--postgre-sql-settings", "file://$sourceFile"
    )

$target = Ensure-DmsEndpoint `
    -EndpointId $TargetEndpointId `
    -EndpointType "target" `
    -Engine "s3" `
    -ExtraArgs @(
        "--s3-settings", "file://$targetFile"
    )


# -------------------------------------------------
# 6. Validate endpoint configurations
# -------------------------------------------------

$source = Get-DmsEndpoint -EndpointId $SourceEndpointId
$target = Get-DmsEndpoint -EndpointId $TargetEndpointId

if ($source.SslMode -ne "require") {
    throw "Source endpoint SSL configuration mismatch."
}

foreach ($key in $sourceConfig.Keys) {
    if (
        [string]$source.PostgreSQLSettings.$key -ne
        [string]$sourceConfig[$key]
    ) {
        throw "Source endpoint setting mismatch: $key"
    }
}

foreach ($key in $targetConfig.Keys) {
    if (
        [string]$target.S3Settings.$key -ne
        [string]$targetConfig[$key]
    ) {
        throw "Target endpoint setting mismatch: $key"
    }
}

Write-Host "Endpoint configuration validation passed."


# -------------------------------------------------
# 7. Test endpoint connectivity
# -------------------------------------------------

function Test-DmsEndpointConnection {
    param(
        [string]$EndpointArn,
        [string]$EndpointName
    )

    $connectionResult = Invoke-AwsJson -CliArgs @(
        "dms", "describe-connections",
        "--filters",
        "Name=endpoint-arn,Values=$EndpointArn",
        "Name=replication-instance-arn,Values=$ReplicationInstanceArn"
    )

    $existing = $connectionResult.Connections |
        Select-Object -First 1

    if ($existing.Status -notin @("testing", "deleting")) {
        Invoke-AwsJson -CliArgs @(
            "dms", "test-connection",
            "--replication-instance-arn",
            $ReplicationInstanceArn,
            "--endpoint-arn", $EndpointArn
        ) | Out-Null
    }

    for ($attempt = 1; $attempt -le 40; $attempt++) {

        Start-Sleep -Seconds 15

        $result = Invoke-AwsJson -CliArgs @(
            "dms", "describe-connections",
            "--filters",
            "Name=endpoint-arn,Values=$EndpointArn",
            "Name=replication-instance-arn,Values=$ReplicationInstanceArn"
        )

        $connection = $result.Connections |
            Select-Object -First 1

        Write-Host "$EndpointName : $($connection.Status)"

        if ($connection.Status -eq "successful") {
            return $connection
        }

        if ($connection.Status -eq "failed") {
            throw (
                "Connection failed: $EndpointName. " +
                $connection.LastFailureMessage
            )
        }
    }

    throw "Connection test timed out: $EndpointName"
}

Write-Host "`n[5/6] Testing endpoint connectivity"

$sourceConnection = Test-DmsEndpointConnection `
    -EndpointArn $source.EndpointArn `
    -EndpointName "PostgreSQL source"

$targetConnection = Test-DmsEndpointConnection `
    -EndpointArn $target.EndpointArn `
    -EndpointName "S3 target"


# -------------------------------------------------
# 8. Consolidated validation report
# -------------------------------------------------

Write-Host "`n[6/6] Final validation"

$summary = [PSCustomObject]@{
    Region                   = $Region
    ReplicationInstance      = $instance.ReplicationInstanceIdentifier
    ReplicationStatus        = $instance.ReplicationInstanceStatus
    PubliclyAccessible       = $instance.PubliclyAccessible
    SourceEndpoint           = $SourceEndpointId
    SourceEndpointArn        = $source.EndpointArn
    SourceConnection         = $sourceConnection.Status
    TargetEndpoint           = $TargetEndpointId
    TargetEndpointArn        = $target.EndpointArn
    TargetConnection         = $targetConnection.Status
    LandingBucket            = $LandingBucket
    LandingPrefix            = $LandingPrefix
    FileFormat               = $targetConfig.DataFormat
    Encryption               = $targetConfig.EncryptionMode
    Versioning               = $versioning.Status
}

$summary | Format-List

Write-Host "`nSESSION 7.6 VALIDATION PASSED" `
    -ForegroundColor Green