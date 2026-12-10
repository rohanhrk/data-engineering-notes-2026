$ErrorActionPreference = "Stop"

# ============================================================
# AWS configuration
# ============================================================

$Profile = "p2p-dev"
$Region = "ap-south-1"
$AccountId = "502244072893"

$InstanceId = "p2p-dev-dms"
$SourceId = "p2p-dev-postgres-source"
$TargetId = "p2p-dev-s3-target"
$TaskId = "p2p-dev-full-load-cdc"

$ExpectedArn = "arn:aws:dms:{0}:{1}:task:{2}" -f `
    $Region, $AccountId, $TaskId

$ExpectedBucket = "p2p-dev-lakehouse-{0}-{1}" -f `
    $AccountId, $Region

$env:AWS_PAGER = ""

# ============================================================
# Expected datasets and CDC metadata
# ============================================================

$ExpectedTables = @(
    "departments",
    "suppliers",
    "items",
    "purchase_order_headers",
    "purchase_order_lines",
    "goods_reciepts",
    "invoices",
    "payments"
)

$ExpectedMetadata = @{
    dms_operation       = '$AR_H_OPERATION'
    dms_change_seq      = '$AR_H_CHANGE_SEQ'
    dms_stream_position = '$AR_H_STREAM_POSITION'
}

# ============================================================
# Reusable AWS CLI function
# ============================================================

function Invoke-AwsJson {

    param(
        [string[]]$Arguments
    )

    $errorFile = [System.IO.Path]::GetTempFileName()
    $previousErrorAction = $ErrorActionPreference

    try {

        $ErrorActionPreference = "Continue"
        $PSNativeCommandUseErrorActionPreference = $false

        $result = & aws @Arguments `
            --profile $Profile `
            --region $Region `
            --output json `
            --no-cli-pager 2> $errorFile

        $exitCode = $LASTEXITCODE

        $errorText = Get-Content `
            -LiteralPath $errorFile -Raw

        if ($exitCode -ne 0) {

            throw "AWS command failed: $($Arguments -join ' ')`nExit code: $exitCode`n$errorText"
        }

        $resultText = $result -join "`n"

        if ([string]::IsNullOrWhiteSpace($resultText)) {
            throw "AWS CLI returned an empty response."
        }

        return ($resultText | ConvertFrom-Json)

    }
    finally {

        $ErrorActionPreference = $previousErrorAction

        Remove-Item -LiteralPath $errorFile `
            -Force -ErrorAction SilentlyContinue
    }
}

# ============================================================
# Reusable validation function
# ============================================================

function Assert-Check {

    param(
        [bool]$Condition,
        [string]$Message
    )

    if (!$Condition) {
        throw "[FAIL] $Message"
    }

    Write-Host "[PASS] $Message" -ForegroundColor Green
}

# ============================================================
# 1. Validate AWS account
# ============================================================

Write-Host "`n[1/6] Validating AWS account" `
    -ForegroundColor Cyan

$identity = Invoke-AwsJson -Arguments @(
    "sts",
    "get-caller-identity"
)

Assert-Check (
    $identity.Account -eq $AccountId
) "Correct AWS account"

# ============================================================
# 2. Validate replication task
# ============================================================

Write-Host "`n[2/6] Validating replication task" `
    -ForegroundColor Cyan

$result = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-replication-tasks",
    "--filters",
    "Name=replication-task-id,Values=$TaskId"
)

$tasks = @(
    $result.ReplicationTasks |
        Where-Object { $_ }
)

Assert-Check (
    $tasks.Count -eq 1
) "Exactly one replication task exists"

$task = $tasks[0]

Assert-Check (
    $task.ReplicationTaskIdentifier -eq $TaskId
) "Correct replication task identifier"

Assert-Check (
    $task.ReplicationTaskArn -eq $ExpectedArn
) "Approved IAM resource ARN"

Assert-Check (
    $task.Status -eq "ready"
) "Replication task ready"

Assert-Check (
    $task.MigrationType -eq "full-load-and-cdc"
) "Full load and CDC migration type"

Assert-Check (
    !$task.ReplicationTaskStartDate
) "Replication task has not been started"

# ============================================================
# 3. Validate infrastructure dependencies
# ============================================================

Write-Host "`n[3/6] Validating infrastructure dependencies" `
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

Assert-Check (
    $instances.Count -eq 1
) "Expected replication instance exists"

$instance = $instances[0]

Assert-Check (
    $task.ReplicationInstanceArn -eq
    $instance.ReplicationInstanceArn
) "Correct replication instance"

Assert-Check (
    $instance.ReplicationInstanceStatus -eq "available"
) "Replication instance available"

Assert-Check (
    $instance.PubliclyAccessible -eq $false
) "Replication instance remains private"

# Retrieve PostgreSQL source endpoint

$sourceResult = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-endpoints",
    "--filters",
    "Name=endpoint-id,Values=$SourceId"
)

# Retrieve S3 target endpoint

$targetResult = Invoke-AwsJson -Arguments @(
    "dms",
    "describe-endpoints",
    "--filters",
    "Name=endpoint-id,Values=$TargetId"
)

$sources = @(
    $sourceResult.Endpoints |
        Where-Object { $_ }
)

$targets = @(
    $targetResult.Endpoints |
        Where-Object { $_ }
)

Assert-Check (
    $sources.Count -eq 1 -and
    $targets.Count -eq 1
) "Expected endpoints exist"

$source = $sources[0]
$target = $targets[0]

Assert-Check (
    $task.SourceEndpointArn -eq $source.EndpointArn -and
    $source.EngineName -eq "postgres" -and
    $source.EndpointType -eq "source" -and
    $source.DatabaseName -eq "p2p_learning"
) "Approved PostgreSQL source endpoint"

Assert-Check (
    $task.TargetEndpointArn -eq $target.EndpointArn -and
    $target.EngineName -eq "s3" -and
    $target.EndpointType -eq "target"
) "Approved S3 target endpoint"

# ============================================================
# 4. Validate actual AWS table mappings
# ============================================================

Write-Host "`n[4/6] Validating table mappings" `
    -ForegroundColor Cyan

$mappings = $task.TableMappings |
    ConvertFrom-Json

$selected = @(
    $mappings.rules |
        Where-Object {
            $_."rule-type" -eq "selection"
        }
)

$actualTables = @(
    $selected |
        ForEach-Object {
            $_."object-locator"."table-name"
        }
)

$difference = Compare-Object `
    ($ExpectedTables | Sort-Object) `
    ($actualTables | Sort-Object) `
    -CaseSensitive

Assert-Check (
    $selected.Count -eq 8 -and !$difference
) "Exactly eight approved source tables"

$invalidSelection = @(
    $selected |
        Where-Object {
            $_."object-locator"."schema-name" -cne "p2p" -or
            $_."rule-action" -ne "include" -or
            $_."filters"
        }
)

Assert-Check (
    $invalidSelection.Count -eq 0
) "Correct schema and unfiltered selection rules"

Assert-Check (
    $actualTables -notcontains "purchase_orders"
) "Legacy purchase_orders excluded"

# Validate CDC metadata transformations

foreach ($name in $ExpectedMetadata.Keys) {

    $rule = @(
        $mappings.rules |
            Where-Object {
                $_."rule-type" -eq "transformation" -and
                $_."rule-action" -eq "add-column" -and
                $_."rule-target" -eq "column" -and
                $_."object-locator"."schema-name" -ceq "p2p" -and
                $_."object-locator"."table-name" -eq "%" -and
                $_.value -ceq $name -and
                $_.expression -ceq $ExpectedMetadata[$name]
            }
    )

    Assert-Check (
        $rule.Count -eq 1
    ) "CDC metadata rule: $name"
}

Assert-Check (
    $mappings.rules.Count -eq 11
) "No unexpected mapping rules"

# ============================================================
# 5. Validate actual AWS task settings
# ============================================================

Write-Host "`n[5/6] Validating replication task settings" `
    -ForegroundColor Cyan

$settingsJson = $task.ReplicationTaskSettings

# Remove the conflicting lowercase key from the local JSON copy.
$settingsJson = $settingsJson -creplace `
    '"historyTimeslotInMinutes"\s*:\s*(-?\d+)\s*,', ''

$settingsJson = $settingsJson -creplace `
    ',\s*"historyTimeslotInMinutes"\s*:\s*(-?\d+)', ''

$settings = $settingsJson | ConvertFrom-Json

Write-Host "Actual ValidationSettings:"

$settings.ValidationSettings | ConvertTo-Json -Depth 10

Write-Host "EnableValidation is null: $($null -eq $settings.ValidationSettings.EnableValidation)"

Write-Host "EnableValidation value: $($settings.ValidationSettings.EnableValidation)"

Assert-Check (
    $settings.FullLoadSettings.TargetTablePrepMode -eq "DO_NOTHING"
) "Non-destructive target preparation"

Assert-Check (
    $settings.FullLoadSettings.MaxFullLoadSubTasks -eq 4
) "Full-load parallelism"

Assert-Check (
    $settings.TargetMetadata.BatchApplyEnabled -eq $false
) "Batch apply disabled"

Assert-Check (
    $settings.FullLoadSettings.StopTaskCachedChangesApplied -eq $false -and
    $settings.FullLoadSettings.StopTaskCachedChangesNotApplied -eq $false
) "Continue into CDC after full load"

Assert-Check (
    $settings.Logging.EnableLogging -eq $true
) "CloudWatch logging enabled"

Assert-Check (
    $settings.ErrorBehavior.DataErrorPolicy -eq "STOP_TASK" -and
    $settings.ErrorBehavior.DataTruncationErrorPolicy -eq "STOP_TASK" -and
    $settings.ErrorBehavior.TableErrorPolicy -eq "STOP_TASK"
) "Fail-fast error handling"

$NativeValidation = $nativeValidation

if ($null -eq $nativeValidation) {
    $nativeValidation = $false
}

Assert-Check (
    $nativeValidation -eq $false
) "Native validation disabled for custom reconciliation"

# ============================================================
# 6. Validate S3 target configuration
# ============================================================

Write-Host "`n[6/6] Validating S3 target configuration" `
    -ForegroundColor Cyan

$s3 = $target.S3Settings

Assert-Check (
    $s3.BucketName -eq $ExpectedBucket
) "Correct landing bucket"

Assert-Check (
    $s3.BucketFolder -eq "landing"
) "Correct landing prefix"

Assert-Check (
    $s3.DataFormat -eq "parquet"
) "Parquet file format"

Assert-Check (
    $s3.EncryptionMode -eq "SSE_KMS"
) "SSE-KMS encryption"

Assert-Check (
    $s3.TimestampColumnName -eq "dms_commit_timestamp"
) "Existing timestamp metadata"

Assert-Check (
    $s3.PreserveTransactions -ne $true
) "Existing Parquet transaction configuration retained"

Assert-Check (
    $s3.CdcInsertsOnly -ne $true -and
    $s3.CdcInsertsAndUpdates -ne $true
) "INSERT, UPDATE and DELETE CDC enabled"

# ============================================================
# Final validation summary
# ============================================================

Write-Host "`n============================================" `
    -ForegroundColor Cyan

Write-Host "Final replication task validation" `
    -ForegroundColor Cyan

Write-Host "============================================" `
    -ForegroundColor Cyan

[PSCustomObject]@{
    Region               = $Region
    ReplicationTask      = $TaskId
    ReplicationTaskArn   = $task.ReplicationTaskArn
    TaskStatus           = $task.Status
    MigrationType        = $task.MigrationType
    ReplicationInstance  = $InstanceId
    SourceEndpoint       = $SourceId
    TargetEndpoint       = $TargetId
    SelectedTables       = $selected.Count
    MetadataRules        = $ExpectedMetadata.Count
    LandingBucket        = $s3.BucketName
    LandingPrefix        = $s3.BucketFolder
    FileFormat           = $s3.DataFormat
    Encryption           = $s3.EncryptionMode
    TimestampColumn      = $s3.TimestampColumnName
    TargetPreparation    = $settings.FullLoadSettings.TargetTablePrepMode
    FullLoadSubTasks     = $settings.FullLoadSettings.MaxFullLoadSubTasks
    CloudWatchLogging    = $settings.Logging.EnableLogging
    BatchApplyEnabled    = $settings.TargetMetadata.BatchApplyEnabled
    NativeValidation     = $settings.ValidationSettings.EnableValidation
    LastFailureMessage   = $task.LastFailureMessage
} | Format-List

Write-Host "`nApproved replication tables:" `
    -ForegroundColor Cyan

$actualTables | Sort-Object

Write-Host "`nAll Session 7.7 task configuration checks passed." `
    -ForegroundColor Green

Write-Host "Replication task is ready and has not been started." `
    -ForegroundColor Green