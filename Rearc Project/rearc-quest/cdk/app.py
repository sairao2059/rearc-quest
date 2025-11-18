#!/usr/bin/env python3
import os
from aws_cdk import App, Environment
from stack import QuestStack

app = App()

QuestStack(
    app,
    "RearcQuestStack",
    env=Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION", "us-east-1"),
    )
)

app.synth()