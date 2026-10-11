"""flashkit - procedural Blender generators for the "Flash!" environment kit.

Run through Blender's bundled Python only:
    blender --background --python blender/build_environment.py -- --out godot/assets/models
"""


def registry():
    """Ordered dict name -> generator(AssetBuilder) for every kit asset."""
    from . import streets, buildings, props, vehicles
    reg = {}
    for mod in (streets, buildings, props, vehicles):
        reg.update(mod.GENERATORS)
    return reg
