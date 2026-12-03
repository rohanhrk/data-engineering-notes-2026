import aws_cdk as cdk

from storage_stack import StorageStack

app = cdk.App()
storage_stack = StorageStack(app, "P2PStorageStack")

app.synth()