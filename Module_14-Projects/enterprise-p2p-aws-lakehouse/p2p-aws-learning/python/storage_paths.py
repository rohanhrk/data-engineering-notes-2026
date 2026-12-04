import os
import json
from pathlib import Path

from dotenv import load_dotenv

project_root = Path(__file__).resolve().parent.parent
env_path = project_root / ".env"

load_dotenv(dotenv_path=env_path)

config_path = project_root / "config" / "storage_config.json"

def load_storage_config():
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)

def get_bucket_name():
    return os.environ["P2P_S3_BUCKET"]

def get_storage_prefix(layer, table_name=None):
    config = load_storage_config()
    layer_config = config["layers"]

    if layer not in layer_config:
        raise ValueError(f"Layer '{layer}' not found in storage configuration.")

    prefix_layer = layer_config[layer]
    schema = config.get("source_schema", "")
    prefix = f"{prefix_layer}/{schema}/"
    
    if not prefix:
        raise ValueError(f"Prefix for layer '{layer}' not found in storage configuration.")

    if table_name:
        if layer != "gold":
            if table_name not in config["source_tables"]:
                raise ValueError(f"Table '{table_name}' not found in storage configuration.")

        if not table_name.isidentifier():
            raise ValueError(f"Invalid table name '{table_name}'. Must be a valid identifier.")

        prefix += f"{table_name}/"
    return prefix

def get_s3_uri(layer, table_name=None):
    bucket_name = get_bucket_name()
    prefix = get_storage_prefix(layer, table_name)
    return f"s3://{bucket_name}/{prefix}"