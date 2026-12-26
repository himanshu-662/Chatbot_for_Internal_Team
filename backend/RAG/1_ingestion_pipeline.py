"""
Ingestion Pipeline (Canonical Alias)
For backwards compatibility with legacy named scripts, this module imports and executes 1_ingection_pipeline.
"""
from importlib import import_module
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

ingection_mod = import_module("1_ingection_pipeline")

load_documents = ingection_mod.load_documents
split_documents = ingection_mod.split_documents
create_vector_store = ingection_mod.create_vector_store
main = ingection_mod.main

if __name__ == "__main__":
    main()

