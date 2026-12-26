"""
Retrieval Pipeline (Canonical Alias)
For backwards compatibility with legacy named scripts, this module imports and executes 2_retrivel_pipeline.
"""
from importlib import import_module
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

retrivel_mod = import_module("2_retrivel_pipeline")

get_allowed_access_levels = retrivel_mod.get_allowed_access_levels
build_retriever_for_role = retrivel_mod.build_retriever_for_role
retrieve_documents = retrivel_mod.retrieve_documents
run_rbac_test_suite = retrivel_mod.run_rbac_test_suite

if __name__ == "__main__":
    run_rbac_test_suite()

