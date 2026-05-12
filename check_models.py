import google.generativeai as genai

API_KEY = "AIzaSyDfM6CLYk9R7dy9fr1ex8S1_SE21VmRtFE"
genai.configure(api_key=API_KEY)

print("Available models:")
print("-" * 50)
for model in genai.list_models():
    if 'generateContent' in model.supported_generation_methods:
        print(f"✓ {model.name}")
        print(f"  Display Name: {model.display_name}")
        print(f"  Description: {model.description[:100]}...")
        print()
