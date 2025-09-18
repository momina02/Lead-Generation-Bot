import os
import pandas as pd
from langchain.document_loaders import PyPDFLoader
from langchain.vectorstores import Chroma
from langchain.embeddings import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.docstore.document import Document
from dotenv import load_dotenv

load_dotenv()

CHROMA_DB_DIR = "chroma_db"

def load_documents(folder_path):
    documents = []

    # Load PDF files
    for filename in os.listdir(folder_path):
        if filename.endswith(".pdf"):
            path = os.path.join(folder_path, filename)
            loader = PyPDFLoader(path)
            documents.extend(loader.load())

        elif filename.endswith((".xlsx", ".xls")):
            path = os.path.join(folder_path, filename)
            df = pd.read_excel(path)
            for _, row in df.iterrows():
                text = "\n".join([f"{col}: {row[col]}" for col in df.columns if pd.notna(row[col])])
                documents.append(Document(page_content=text))

    return documents

def store_to_chroma(docs):
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    split_docs = splitter.split_documents(docs)

    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")  # Fast, good quality
    vectorstore = Chroma.from_documents(split_docs, embeddings, persist_directory=CHROMA_DB_DIR)
    vectorstore.persist()
    return vectorstore

if __name__ == "__main__":
    docs = load_documents("byd data")
    store_to_chroma(docs)
    print("✅ Documents embedded and saved to ChromaDB")
