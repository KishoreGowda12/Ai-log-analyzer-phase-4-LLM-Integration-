from src.services.bedrock_llm import BedrockLLM

llm = BedrockLLM()

response = llm.generate("Explain timeout error in logs simply")
print("\nLLM RESPONSE:\n")
print(response)
