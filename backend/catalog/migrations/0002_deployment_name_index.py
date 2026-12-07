from tortoise import migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    operations = [
        ops.AddIndex(
            "DeploymentModel",
            ops.Index(fields=("name",), name="idx_catalog_deployment_name"),
        ),
    ]
