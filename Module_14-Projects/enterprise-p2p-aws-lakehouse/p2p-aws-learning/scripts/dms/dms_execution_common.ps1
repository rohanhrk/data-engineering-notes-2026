$ErrorActionPreference = "Stop"

$script:AwsProfile = "p2p-dev"
$script:AwsRegion = "ap-south-1"
$script:TaskIdentifier = "p2p-dev-full-load-cdc"
$script:InstanceIdentifier = "p2p-dev-dms"

$script:ApprovedTables = @(
    "departments",
    "suppliers",
    "items",
    "purchase_order_headers",
    "purchase_order_lines",
    "goods_reciepts",
    "invoices",
    "payments"
)

$script:RepositoryRoot = (
    Resolve-Path (Join-Path $PSScriptRoot "../..")
).Path

$script:EvidenceDirectory = Join-Path `
    $script:RepositoryRoot "artifacts/dms"

New-Item `
    -ItemType Directory `
    -Path $script:EvidenceDirectory `
    -Force | Out-Null


function Invoke-P2PAws {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments
    )

    $result = & aws @Arguments `
        --profile $script:AwsProfile `
        --region $script:AwsRegion `
        --output json `
        --no-cli-pager

    if ($LASTEXITCODE -ne 0) {
        throw "AWS CLI command failed: $($Arguments -join ' ')"
    }

    if ($result) {
        return ($result | Out-String | ConvertFrom-Json)
    }
}


function Assert-P2PCheck {
    param(
        [bool]$Condition,
        [string]$Message
    )

    if (-not $Condition) {
        throw "[FAIL] $Message"
    }

    Write-Host "[PASS] $Message" -ForegroundColor Green
}


function Get-P2PDmsTask {

    $response = Invoke-P2PAws -Arguments @(
        "dms",
        "describe-replication-tasks",
        "--filters",
        "Name=replication-task-id,Values=$script:TaskIdentifier"
    )

    $tasks = @($response.ReplicationTasks)

    if ($tasks.Count -ne 1) {
        throw "Expected exactly one replication task."
    }

    return $tasks[0]
}


function Get-P2PDmsInstance {

    $response = Invoke-P2PAws -Arguments @(
        "dms",
        "describe-replication-instances",
        "--filters",
        "Name=replication-instance-id,Values=$script:InstanceIdentifier"
    )

    $instances = @($response.ReplicationInstances)

    if ($instances.Count -ne 1) {
        throw "Expected exactly one replication instance."
    }

    return $instances[0]
}


function Get-P2PDmsEndpoint {
    param(
        [string]$EndpointArn
    )

    $response = Invoke-P2PAws -Arguments @(
        "dms",
        "describe-endpoints",
        "--filters",
        "Name=endpoint-arn,Values=$EndpointArn"
    )

    $endpoints = @($response.Endpoints)

    if ($endpoints.Count -ne 1) {
        throw "Expected exactly one endpoint."
    }

    return $endpoints[0]
}