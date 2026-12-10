
param(
    [switch]$Create
)

$ErrorActionPreference = "Stop"

$Profile = "p2p-dev"
$Region = "ap-south-1"
$AccountId = "502244072893"

$InstanceId = "p2p-dev-dms"
$SourceId = "p2p-dev-postgres-source"
$TargetId = "p2p-dev-s3-target"
$TaskId = "p2p-dev-full-load-cdc"

$Bucket = "p2p-dev-lakehouse-$AccountId-$Region"

$ExpectedTaskArn = `
    "arn:aws:dms:${Region}:${AccountId}:task:${TaskId}"

$env:AWS_PAGER = ""

$Root = (Resolve-Path `
    (Join-Path $PSScriptRoot "../..")).Path

$MappingPath = Join-Path $Root `
    "ingestion/dms/table_mappings.json"

$SettingsPath = Join-Path $Root `
    "ingestion/dms/task_settings.json"



function Invoke-AwsJson {

    param(
        [string[]]$Arguments,
        [switch]$AllowNotFound
    )

    $previousErrorAction = $ErrorActionPreference

    try {
        $ErrorActionPreference = "Continue"

        $result = & aws @Arguments `
            --profile $Profile `
            --region $Region `
            --output json `
            --no-cli-pager 2>&1

        $exitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorAction
    }

    $resultText = ($result | ForEach-Object {
        $_.ToString()
    }) -join "`n"

    if ($exitCode -ne 0) {

        if (
            $AllowNotFound -and
            $resultText -match "ResourceNotFoundFault" -and
            $resultText -match "DescribeReplicationTasks"
        ) {
            return [PSCustomObject]@{
                ReplicationTasks = @()
            }
        }

        throw "AWS command failed: $($Arguments -join ' ')`n$resultText"
    }

    if ($resultText) {
        return ($resultText | ConvertFrom-Json)
    }
}



Write-Host "`n[1/8] Validating AWS identity" `
    -ForegroundColor Cyan

$identity = Invoke-AwsJson -Arguments @(
    "sts",
    "get-caller-identity"
)

if ($identity.Account -ne $AccountId) {
    throw "Unexpected AWS account."
}

Write-Host "AWS account verified."


Write-Host "`n[2/8] Validating configuration files" `
    -ForegroundColor Cyan

if (!(Test-Path $MappingPath)) {
    throw "Table mappings file not found."
}

if (!(Test-Path $SettingsPath)) {
    throw "Task settings file not found."
}

$mappings = Get-Content $MappingPath -Raw |
    ConvertFrom-Json

$settings = Get-Content $SettingsPath -Raw |
    ConvertFrom-Json

$expectedTables = @(
    "departments",
    "suppliers",
    "items",
    "purchase_order_headers",
    "purchase_order_lines",
    "goods_reciepts",
    "invoices",
    "payments"
)

$selectionRules = @(
    $mappings.rules | Where-Object {
        $_."rule-type" -eq "selection"
    }
)

if ($selectionRules.Count -ne 8) {
    throw "Exactly eight selection rules are required."
}

$invalidRules = @(
    $selectionRules | Where-Object {
        $_."object-locator"."schema-name" -cne "p2p" -or
        $_."rule-action" -ne "include" -or
        $_."filters"
    }
)

if ($invalidRules.Count -gt 0) {
    throw "Unexpected selection rule or filter."
}

$actualTables = @(
    $selectionRules | ForEach-Object {
        $_."object-locator"."table-name"
    }
)

$difference = Compare-Object `
    ($expectedTables | Sort-Object) `
    ($actualTables | Sort-Object) `
    -CaseSensitive

if ($difference) {
    throw "Unexpected table mapping configuration."
}

$expectedMetadata = @{
    dms_operation       = '$AR_H_OPERATION'
    dms_change_seq      = '$AR_H_CHANGE_SEQ'
    dms_stream_position = '$AR_H_STREAM_POSITION'
}

$transformations = @(
    $mappings.rules | Where-Object {
        $_."rule-type" -eq "transformation"
    }
)

if ($transformations.Count -ne 3 -or
    $mappings.rules.Count -ne 11) {
    throw "Unexpected transformation rule count."
}

foreach ($name in $expectedMetadata.Keys) {

    $rule = @(
        $transformations | Where-Object {
            $_.value -ceq $name -and
            $_.expression -ceq $expectedMetadata[$name] -and
            $_."rule-action" -eq "add-column" -and
            $_."rule-target" -eq "column" -and
            $_."object-locator"."schema-name" -ceq "p2p" -and
            $_."object-locator"."table-name" -eq "%"
        }
    )

    if ($rule.Count -ne 1) {
        throw "Invalid metadata rule: $name"
    }
}

if (
    $settings.FullLoadSettings.TargetTablePrepMode `
        -ne "DO_NOTHING" -or
    $settings.TargetMetadata.BatchApplyEnabled `
        -ne $false -or
    $settings.Logging.EnableLogging -ne $true -or
    $settings.FullLoadSettings.StopTaskCachedChangesApplied `
        -ne $false -or
    $settings.FullLoadSettings.StopTaskCachedChangesNotApplied `
        -ne $false
) {
    throw "Unexpected replication task settings."
}

Write-Host "Eight datasets and CDC metadata verified."


Write-Host "`n[3/8] Checking replication instance" `
    -ForegroundColor Cyan

$instanceResult = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-replication-instances",
    "--filters",
    "Name=replication-instance-id,Values=$InstanceId"
)

$instances = @(
    $instanceResult.ReplicationInstances |
        Where-Object { $_ }
)

if ($instances.Count -ne 1) {
    throw "Expected exactly one replication instance."
}

$instance = $instances[0]

if ($instance.ReplicationInstanceStatus -ne "available") {
    throw "Replication instance is not available."
}

if ($instance.PubliclyAccessible -ne $false) {
    throw "Replication instance must remain private."
}

Write-Host "Existing private replication instance verified."


Write-Host "`n[4/8] Checking existing endpoints" `
    -ForegroundColor Cyan

$sourceResult = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-endpoints",
    "--filters",
    "Name=endpoint-id,Values=$SourceId"
)

$targetResult = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-endpoints",
    "--filters",
    "Name=endpoint-id,Values=$TargetId"
)

$sources = @($sourceResult.Endpoints | Where-Object { $_ })
$targets = @($targetResult.Endpoints | Where-Object { $_ })

if ($sources.Count -ne 1 -or $targets.Count -ne 1) {
    throw "Expected source or target endpoint not found."
}

$source = $sources[0]
$target = $targets[0]

if ($source.EndpointType -ne "source" -or
    $source.EngineName -ne "postgres" -or
    $source.DatabaseName -ne "p2p_learning" -or
    $target.EndpointType -ne "target" -or
    $target.EngineName -ne "s3") {

    throw "Unexpected endpoint configuration."
}

$s3 = $target.S3Settings

if (
    $s3.BucketName -ne $Bucket -or
    $s3.BucketFolder -ne "landing" -or
    $s3.DataFormat -ne "parquet" -or
    $s3.EncryptionMode -ne "SSE_KMS" -or
    $s3.TimestampColumnName -ne "dms_commit_timestamp" -or
    $s3.PreserveTransactions -eq $true -or
    $s3.CdcInsertsOnly -eq $true -or
    $s3.CdcInsertsAndUpdates -eq $true
) {
    throw "Unexpected S3 target settings. Do not modify automatically."
}

Write-Host "Existing source and target endpoints verified."


Write-Host "`n[5/8] Checking endpoint connections" `
    -ForegroundColor Cyan

$connectionResult = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-connections",
    "--filters",
    "Name=replication-instance-arn,Values=$($instance.ReplicationInstanceArn)"
)

foreach ($endpoint in @($source, $target)) {

    $connection = @(
        $connectionResult.Connections |
            Where-Object {
                $_.EndpointArn -eq $endpoint.EndpointArn
            }
    )

    if (
        $connection.Count -ne 1 -or
        $connection[0].Status -ne "successful"
    ) {
        throw "Endpoint connection is not successful: $($endpoint.EndpointIdentifier)"
    }
}

Write-Host "Both endpoint connections verified."


Write-Host "`n[6/8] Checking existing replication task" `
    -ForegroundColor Cyan

$taskResult = Invoke-AwsJson -AllowNotFound -Arguments @(
    "dms",
    "describe-replication-tasks",
    "--filters",
    "Name=replication-task-id,Values=$TaskId"
)

$existingTasks = @(
    $taskResult.ReplicationTasks |
        Where-Object { $_ }
)

if ($existingTasks.Count -gt 1) {
    throw "Unexpected duplicate task identifiers."
}

if ($existingTasks.Count -eq 1) {

    $existingTask = $existingTasks[0]

    if ($existingTask.ReplicationTaskArn -ne $ExpectedTaskArn) {
        throw "Existing task ARN does not match approved IAM scope."
    }

    Write-Host "Task already exists. No new task will be created." `
        -ForegroundColor Yellow

    $existingTask |
        Select-Object ReplicationTaskIdentifier,
                      ReplicationTaskArn,
                      MigrationType,
                      Status |
        Format-List

    return
}

Write-Host "No task exists with the approved identifier."


Write-Host "`n[7/8] Replication task creation plan" `
    -ForegroundColor Cyan

[PSCustomObject]@{
    TaskIdentifier      = $TaskId
    ResourceIdentifier  = $TaskId
    ExpectedTaskArn     = $ExpectedTaskArn
    MigrationType       = "full-load-and-cdc"
    ReplicationInstance = $InstanceId
    SourceEndpoint      = $SourceId
    TargetEndpoint      = $TargetId
    SelectedTables      = $actualTables.Count
    StartTask           = $false
} | Format-List

if (!$Create) {

    Write-Host "Readiness checks passed. No resource was created." `
        -ForegroundColor Green

    return
}


Write-Host "`nCreating replication task" `
    -ForegroundColor Cyan

$created = Invoke-AwsJson -Arguments @(
    "dms",
    "create-replication-task",
    "--replication-task-identifier", $TaskId,
    "--resource-identifier", $TaskId,
    "--source-endpoint-arn", $source.EndpointArn,
    "--target-endpoint-arn", $target.EndpointArn,
    "--replication-instance-arn", $instance.ReplicationInstanceArn,
    "--migration-type", "full-load-and-cdc",
    "--table-mappings", "file://$MappingPath",
    "--replication-task-settings", "file://$SettingsPath"
)

$taskArn = $created.ReplicationTask.ReplicationTaskArn

if ($taskArn -ne $ExpectedTaskArn) {
    throw "Created task ARN differs from approved ARN. Stop and investigate."
}


Write-Host "`n[8/8] Waiting for task readiness" `
    -ForegroundColor Cyan

$ready = $false

for ($attempt = 1; $attempt -le 60; $attempt++) {

    $result = Invoke-AwsJson -Arguments @(
        "dms",
        "describe-replication-tasks",
        "--filters",
        "Name=replication-task-arn,Values=$taskArn"
    )

    $task = $result.ReplicationTasks[0]

    Write-Host "Attempt $attempt - Status: $($task.Status)"

    if ($task.Status -eq "ready") {
        $ready = $true
        break
    }

    if ($task.Status -in @(
        "failed",
        "error",
        "deleting",
        "running",
        "stopped"
    )) {
        throw "Unexpected task status: $($task.Status). $($task.LastFailureMessage)"
    }

    Start-Sleep -Seconds 10
}

if (!$ready) {
    throw "Task readiness timed out. Inspect existing task; do not recreate."
}

$task |
    Select-Object ReplicationTaskIdentifier,
                  ReplicationTaskArn,
                  MigrationType,
                  Status |
    Format-List

Write-Host "Replication task is ready and has not been started." `
    -ForegroundColor Green
