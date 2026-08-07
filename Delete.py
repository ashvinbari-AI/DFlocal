from pinecone import Pinecone 
from dotenv import load_dotenv
import os

load_dotenv()

pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

index = pc.Index(os.getenv("PINECONE_INDEX"))

# Delete all vectors from the default namespace
index.delete(delete_all=True) 


print("All vectors deleted successfully.") 

# from pinecone import Pinecone
# from dotenv import load_dotenv
# import os

# load_dotenv()

# pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
# index = pc.Index(os.getenv("PINECONE_INDEX"))

# stats = index.describe_index_stats()

# print(stats)