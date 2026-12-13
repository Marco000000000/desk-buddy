"""Profili Cura per la Voxelab Aquila C2 (PLA) e i pezzi del case Desk Buddy.
Uso: python make_profiles.py <definition_id> <setting_version> <cartella_uscita>
Scrive i file quality_changes (globale + estrusore) da copiare in %APPDATA%\\cura\\<ver>\\quality_changes
e un .curaprofile per ciascun profilo (Preferenze > Profili > Importa)."""
import sys, os, zipfile, urllib.parse

COMMON_GLOBAL = {
    "layer_height": 0.2, "layer_height_0": 0.24,
    "adhesion_type": "brim", "support_enable": False,
    "material_bed_temperature": 60, "material_bed_temperature_layer_0": 60,
    "retraction_combing": "noskin",
}
COMMON_EXTR = {
    "material_print_temperature": 210, "material_print_temperature_layer_0": 215,
    "speed_print": 50, "speed_layer_0": 20, "speed_travel": 150, "speed_travel_layer_0": 80,
    "wall_line_count": 3, "top_layers": 5, "bottom_layers": 4,
    "infill_sparse_density": 20, "infill_pattern": "gyroid",
    "retraction_amount": 5, "retraction_speed": 40,
    "cool_fan_full_layer": 4, "cool_fan_speed": 100,
    "brim_width": 5,
    "skirt_line_count": 2, "skirt_gap": 5,
    "initial_layer_line_width_factor": 110,
    "z_seam_type": "back",
}
PROFILES = {
    "Desk Buddy - Test primo strato": (
        {"layer_height_0": 0.3, "adhesion_type": "skirt"},
        {"speed_layer_0": 20, "initial_layer_line_width_factor": 100}),
    "Desk Buddy - Case PLA": ({}, {}),
    "Desk Buddy - Case con supporti (3A)": (
        {"support_enable": True, "support_type": "everywhere"},
        {"support_angle": 55, "support_pattern": "zigzag", "support_infill_rate": 12,
         "support_z_distance": 0.2}),
}

def fmt(v):
    if isinstance(v, bool): return str(v)
    return str(v)

def cfg(name, definition, sv, values, extruder):
    lines = ["[general]", "version = 4", f"name = {name}", f"definition = {definition}", "",
             "[metadata]", "type = quality_changes", "quality_type = standard"]
    if extruder:
        lines += ["intent_category = default", "position = 0"]
    lines += [f"setting_version = {sv}", "", "[values]"]
    lines += [f"{k} = {fmt(v)}" for k, v in sorted(values.items())]
    return "\n".join(lines) + "\n"

def main(definition, sv, out):
    os.makedirs(out, exist_ok=True)
    for name, (g, e) in PROFILES.items():
        gv = dict(COMMON_GLOBAL, **g); ev = dict(COMMON_EXTR, **e)
        slug = urllib.parse.quote_plus(name.lower())
        gtxt = cfg(name, definition, sv, gv, False)
        etxt = cfg(name, definition, sv, ev, True)
        gfile = f"{definition}_{slug}.inst.cfg"
        efile = f"{definition}_extruder_0_{slug}.inst.cfg"
        open(os.path.join(out, gfile), "w", newline="\n").write(gtxt)
        open(os.path.join(out, efile), "w", newline="\n").write(etxt)
        with zipfile.ZipFile(os.path.join(out, name + ".curaprofile"), "w") as z:
            z.writestr(name.replace(" ", "_") + "_global", gtxt)
            z.writestr(name.replace(" ", "_") + "_extruder_0", etxt)
    print("ok", out)

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3])
