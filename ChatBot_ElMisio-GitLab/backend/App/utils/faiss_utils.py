from langchain_community.vectorstores import FAISS
import os

def create_faiss_indices(categoryNames, allDocuments, embeddings, index_directory):
    os.makedirs(index_directory, exist_ok=True)

    print(f"\n------------------------------------------------------\n")

    if not os.path.isdir(index_directory):
        raise FileNotFoundError(f"Directorio FAISS Index no encontrado: {index_directory}")

    indices_por_categoria = {}

    for category in categoryNames:
        documents_thisCategory = [doc for doc in allDocuments if doc.metadata["category"] == category]

        if not documents_thisCategory:
            print(f"\nAVISO: indice FAISS de '{category}' no fue creado, no tiene documentos")
        else:
            index_directory_cat = os.path.join(index_directory, category)
            os.makedirs(index_directory_cat, exist_ok=True)

            faiss_pkl_path = os.path.join(index_directory_cat, "index.pkl")
            if not os.path.exists(faiss_pkl_path):
                vectorstore = FAISS.from_documents(documents_thisCategory, embeddings)
                vectorstore.save_local(index_directory_cat)
                print(f"\nFAISS PKL de '{category}' creado y guardado en: \n\t{faiss_pkl_path}")
            else:
                print(f"\nFAISS PKL de '{category}' ya existe y será usado: \n\t{faiss_pkl_path}")
                vectorstore = FAISS.load_local(index_directory_cat, embeddings=embeddings, allow_dangerous_deserialization=True)

            indices_por_categoria[category] = vectorstore

            print(f"indice FAISS de '{category}' creado correctamente")

    return indices_por_categoria

def load_faiss_indices(categoryNames, embeddings, index_directory):
    indices = {}

    print(f"\n------------------------------------------------------\n")

    for category in categoryNames:
        path = os.path.join(index_directory, category)
        faiss_pkl_path = os.path.join(path, "index.pkl")
        if os.path.isdir(path):
            if not os.path.exists(faiss_pkl_path):
                print(f"\nFAISS PKL de '{category}' NO encontrado al cargar: \n\t{faiss_pkl_path}")
            else:
                print(f"\nFAISS PKL de '{category}' encontrado y usado al cargar: \n\t{faiss_pkl_path}")
            try:
                indices[category] = FAISS.load_local(path, embeddings=embeddings, allow_dangerous_deserialization=True)
            except Exception as e:
                print(f"Error cargando índice de {category}: {e}")
    return indices

##------------------------------------------------------------------------------------------------

from langchain_community.vectorstores import FAISS
import os

# --- NUEVO: crear/cargar FAISS global ----------------------------------------
def create_global_faiss(allDocuments, embeddings, index_directory):
    os.makedirs(index_directory, exist_ok=True)
    global_dir = os.path.join(index_directory, "_GLOBAL")
    os.makedirs(global_dir, exist_ok=True)
    pkl = os.path.join(global_dir, "index.pkl")

    if not os.path.exists(pkl):
        vstore = FAISS.from_documents(allDocuments, embeddings)
        vstore.save_local(global_dir)
        print(f"\nFAISS GLOBAL creado en: {pkl}")
    else:
        print(f"\nFAISS GLOBAL ya existe y será usado: {pkl}")
        vstore = FAISS.load_local(global_dir, embeddings=embeddings, allow_dangerous_deserialization=True)
    return vstore

def load_global_faiss(embeddings, index_directory):
    global_dir = os.path.join(index_directory, "_GLOBAL")
    pkl = os.path.join(global_dir, "index.pkl")
    if not os.path.isdir(global_dir) or not os.path.exists(pkl):
        print(f"\nFAISS GLOBAL no encontrado: {pkl}")
        return None
    print(f"\nFAISS GLOBAL encontrado y usado: {pkl}")
    return FAISS.load_local(global_dir, embeddings=embeddings, allow_dangerous_deserialization=True)

# --- Opcional: consulta agregada sobre TODOS los índices por categoría --------
def similarity_search_all_indices(query, indices_por_categoria, k_total=80):
    """Devuelve lista [(doc, dist)] fusionando top-k por cada índice de categoría."""
    pairs = []
    if not indices_por_categoria:
        return pairs
    per_index = max(5, k_total // max(1, len(indices_por_categoria)))
    for cat, vstore in indices_por_categoria.items():
        try:
            pairs.extend(vstore.similarity_search_with_score(query, k=per_index))
        except Exception:
            pass
    # Ordenar por menor distancia y recortar
    pairs.sort(key=lambda t: float(t[1]))
    return pairs[:k_total]