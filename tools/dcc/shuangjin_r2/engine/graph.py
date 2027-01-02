"""A small vocabulary for building Unreal material graphs in Python. Runs inside the lab editor."""
import unreal as ue

EDIT = ue.MaterialEditingLibrary
ASSET = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
WIDE = {1: ue.CustomMaterialOutputType.CMOT_FLOAT1, 2: ue.CustomMaterialOutputType.CMOT_FLOAT2,
        3: ue.CustomMaterialOutputType.CMOT_FLOAT3, 4: ue.CustomMaterialOutputType.CMOT_FLOAT4}


def props(obj, **fields):
    for key, value in fields.items():
        obj.set_editor_property(key, value)
    return obj


def save(asset):
    if not ASSET.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError('Cannot save ' + asset.get_path_name())
    return asset


def create(path, kind, factory):
    folder, name = path.rsplit('/', 1)
    asset = ASSET.load_asset(path) if ASSET.does_asset_exist(path) else TOOLS.create_asset(name, folder, kind, factory)
    if not isinstance(asset, kind):
        raise RuntimeError(f'Cannot create {path}')
    return asset


class Wire:
    """One output of one node. `wire.r` picks a channel of a texture sample."""

    def __init__(self, node, pin=''):
        self.node, self.pin = node, pin

    def __getattr__(self, name):
        if name in ('r', 'g', 'b', 'a', 'rgb'):
            return Wire(self.node, name.upper())
        raise AttributeError(name)


class Graph:
    def __init__(self, path, **fields):
        self.mat = create(path, ue.Material, ue.MaterialFactoryNew())
        EDIT.delete_all_material_expressions(self.mat)
        EDIT.set_base_material_usage(self.mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        EDIT.set_base_material_usage(self.mat, ue.MaterialUsage.MATUSAGE_MORPH_TARGETS)
        props(self.mat, **fields)
        self.count = 0

    def node(self, kind, **fields):
        self.count += 1
        node = EDIT.create_material_expression(self.mat, getattr(ue, 'MaterialExpression' + kind),
                                               -260 * (self.count // 12) - 300, 170 * (self.count % 12) - 900)
        return props(node, **fields)

    def feed(self, wire, node, pin):
        # Nodes disagree about 'Base Color' and 'BaseColor', so spaces do not count.
        pin = {str(n).replace(' ', ''): str(n) for n in EDIT.get_material_expression_input_names(node)}.get(
            pin.replace(' ', ''), pin)
        if not EDIT.connect_material_expressions(wire.node, wire.pin, node, pin):
            raise RuntimeError(f'{self.mat.get_name()}: cannot connect {wire.pin!r} to {pin!r}. Inputs are '
                               f'{list(EDIT.get_material_expression_input_names(node))}, outputs are '
                               f'{list(EDIT.get_material_expression_output_names(wire.node))}')

    def scalar(self, name, value, group='Look', **fields):
        return Wire(self.node('ScalarParameter', parameter_name=name, default_value=value, group=group, **fields))

    def vector(self, name, value, group='Look'):
        return Wire(self.node('VectorParameter', parameter_name=name, group=group,
                              default_value=ue.LinearColor(*value)), 'RGBA')

    def world(self, collection, name):
        return Wire(self.node('CollectionParameter', collection=collection, parameter_name=name))

    def uv(self, index=0):
        return Wire(self.node('TextureCoordinate', coordinate_index=index))

    def texture(self, name, default, uv=None):
        kind = {'D': 'COLOR', 'DA': 'COLOR', 'N': 'NORMAL'}.get(name.rsplit('_', 1)[-1], 'MASKS')
        node = self.node('TextureSampleParameter2D', parameter_name=name, texture=default, group='Maps',
                         sampler_type=getattr(ue.MaterialSamplerType, 'SAMPLERTYPE_' + kind),
                         sampler_source=ue.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if uv is not None:
            self.feed(uv, node, 'UVs')
        return Wire(node, 'RGB')

    def code(self, note, width, body, **inputs):
        """An HLSL node. Inputs keep their names, so the code below reads as it runs."""
        node = self.node('Custom', description=note, code=body, output_type=WIDE[width],
                         inputs=[props(ue.CustomInput(), input_name=name) for name in inputs])
        for name, wire in inputs.items():
            self.feed(wire, node, name)
        return Wire(node)

    def node_wire(self, kind, **fields):
        return Wire(self.node(kind, **fields))

    def side(self):
        """+1 on the front of a two-sided surface, -1 on its back."""
        return self.node_wire('TwoSidedSign')

    def up(self):
        return self.node_wire('VertexNormalWS')

    def closure(self, kind, wires, **fields):
        node = self.node('Substrate' + kind, **fields)
        for pin, wire in wires.items():
            self.feed(wire, node, pin)
        return Wire(node)

    def out(self, wire, target):
        if not EDIT.connect_material_property(wire.node, wire.pin, getattr(ue.MaterialProperty, 'MP_' + target)):
            raise RuntimeError(f'{self.mat.get_name()}: cannot connect {target}')

    def finish(self):
        ue.log(f'SJ2_FINAL {self.mat.get_name()}')     # lab.py counts compile failures only from here on.
        EDIT.recompile_material(self.mat)
        return save(self.mat)
