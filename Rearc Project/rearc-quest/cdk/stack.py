import os
from constructs import Construct
from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_s3 as s3,
    aws_lambda as _lambda,
    aws_sqs as sqs,
    aws_events as events,
    aws_events_targets as targets,
    aws_s3_notifications as s3n,
)

class QuestStack(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        # S3 bucket for storing data
        bucket = s3.Bucket(
            self,
            "QuestBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True
        )

        # SQS queue that receives events when JSON files are created
        queue = sqs.Queue(self, "QuestQueue")

        # Lambda that runs Part 1 + Part 2
        quest_lambda = _lambda.Function(
            self,
            "QuestLambda",
            runtime=_lambda.Runtime.PYTHON_3_9,
            handler="lambda_handler.handler",
            code=_lambda.Code.from_asset("../lambda"),
            environment={
                "S3_BUCKET": bucket.bucket_name,
            },
            timeout=Duration.minutes(5),
        )

        # Permissions
        bucket.grant_read_write(quest_lambda)
        queue.grant_send_messages(quest_lambda)

        # Run lambda daily (Part 4 requirement)
        rule = events.Rule(
            self,
            "DailyRule",
            schedule=events.Schedule.rate(Duration.days(1)),
        )
        rule.add_target(targets.LambdaFunction(quest_lambda))

        # S3 → SQS notifications (send message when JSON created)
        notification = s3n.SqsDestination(queue)
        bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            notification,
            s3.NotificationKeyFilter(prefix="data/", suffix=".json")
        )

        # Allow lambda to consume queue messages
        queue.grant_consume_messages(quest_lambda)