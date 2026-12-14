
{{
    config(
        materialized="table",
        schema="validation"
    )
}}


-- ==================================================
-- HOST DATA QUALITY RULES
-- ==================================================

{% set rules = [

    {
        "condition":
            "b.host_id <= 0",

        "reason": "INVALID_HOST_ID"
    },

    {
        "condition":
            "b.host_name IS NULL
             OR TRIM(b.host_name) = ''",

        "reason": "MISSING_HOST_NAME"
    },

    {
        "condition":
            "b.host_since IS NULL",

        "reason": "MISSING_HOST_SINCE"
    },

    {
        "condition":
            "b.host_since > CURRENT_DATE()",

        "reason": "FUTURE_HOST_SINCE"
    },

    {
        "condition":
            "b.is_superhost IS NULL",

        "reason": "MISSING_SUPERHOST_FLAG"
    },

    {
        "condition":
            "b.response_rate IS NULL",

        "reason": "MISSING_RESPONSE_RATE"
    },

    {
        "condition":
            "b.response_rate < 0
             OR b.response_rate > 100",

        "reason": "INVALID_RESPONSE_RATE"
    }

] %}


-- ==================================================
-- EXECUTE METADATA-DRIVEN VALIDATION
-- ==================================================

{{ validate_records(
    source_relation=ref('bronze_hosts'),
    key='HOST_ID',
    rules=rules
) }}