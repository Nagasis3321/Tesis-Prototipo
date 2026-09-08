import pickle
import os
from App.embeddings.hf_embeddings import embeddings


path_modelos = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "modelos/clasificador.pkl")

with open(path_modelos, "rb") as f:
    clasificador = pickle.load(f)

def clasificar_question(question):
    question_vector = embeddings.embed_query(question)
    category = clasificador.predict([question_vector])[0]
    return category
