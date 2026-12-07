"""Image->3D backends for the Holosmith compute node.

Each backend module exposes:
    NAME: str
    available() -> (bool, reason)
    generate(image_paths: list[str], params: dict, out_path: str, progress: callable) -> dict(meta)
writing a mesh file (GLB preferred) to out_path.

Any custom pipeline can be plugged in without code changes:
    HS_GEN3D_ENTRY="my_module:my_function"   # same signature as generate()
"""
