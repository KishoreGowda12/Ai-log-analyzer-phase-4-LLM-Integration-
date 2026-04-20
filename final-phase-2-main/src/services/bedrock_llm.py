import boto3
import json


class BedrockLLM:
    def __init__(self, region="ap-south-1"):
        """
        Initialize AWS Bedrock client
        """
        self.client = boto3.client(
            "bedrock-runtime",
            region_name=region
        )

    def generate(self, prompt):
        """
        Generate response from AWS Bedrock LLM
        """

        body = json.dumps({
            "prompt": prompt,
            "max_gen_len": 300,
            "temperature": 0.5
        })

        try:
            response = self.client.invoke_model(
                modelId="meta.llama3-8b-instruct-v1:0",
                body=body
            )

            result = json.loads(response["body"].read())

            return result.get("generation", "No response generated.")

        except Exception as e:
            return f"Bedrock Error: {str(e)}"
