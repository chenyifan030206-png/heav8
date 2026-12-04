"""Generate blank intake CSVs and check relational and measurement integrity."""
import argparse
import csv
from pathlib import Path


SCHEMA = {
    "recipes": "recipe_id role material_id powder_lot_id substrate_grade machine_id process_scale E_norm M_norm S_norm power_set_W power_observed_W speed_set_mm_s speed_observed_mm_s feeder_rpm feed_measured_g_min feed_calibration_id spot_diameter_mm spot_definition laser_mode carrier_gas carrier_flow_L_min shielding_gas shielding_flow_L_min preheat_C hatch_mm overlap_pct layer_step_mm interlayer_s scan_strategy source_locator",
    "tracks": "track_id recipe_id use_role build_id batch_id plate_id substrate_lot_id independence_group run_order run_timestamp operator_code status log_locator",
    "builds": "build_id recipe_id use_role batch_id plate_id substrate_lot_id independence_group run_order run_timestamp operator_code status length_mm width_mm height_mm layer_count heat_treatment_code log_locator",
    "specimens": "specimen_id build_id specimen_type orientation_relative_scan orientation_relative_build location_code thickness_mm width_mm area_mm2 gauge_length_mm gauge_definition gauge_method standard_id machining batch_id valid_status source_locator",
    "hardness_measurements": "measurement_id track_id build_id specimen_id section_id indent_index x_mm y_mm z_mm location_basis hv_value load_kgf dwell_s diagonal_1_um diagonal_2_um qc_status raw_locator",
    "geometry_measurements": "measurement_id track_id build_id section_id position_mm response_id value unit detection_limit detectable_range method definition_code qc_status raw_locator",
    "tensile_measurements": "measurement_id specimen_id Rp02_MPa UTS_MPa EL_percent EL_definition gauge_length_mm strain_method test_speed_mm_min strain_rate_per_s temperature_C extraction_version fracture_location qc_status raw_curve_path raw_curve_sha256 source_locator",
    "failure_registry": "event_id recipe_id track_id build_id specimen_id stage failure_code detectable_range method disposition detected_at reason raw_locator",
}
SCHEMA = {name:tuple(fields.split()) for name,fields in SCHEMA.items()}
KEY = {name:fields[0] for name,fields in SCHEMA.items()}
FOREIGN = {"recipe_id":"recipes","track_id":"tracks","build_id":"builds","specimen_id":"specimens"}
ROLES = {"DEV","PROSPECTIVE","PROSPECTIVE_BLOCK_REFERENCE"}
PARENTS = {
    "specimens":("build_id",),
    "hardness_measurements":("track_id","build_id","specimen_id"),
    "geometry_measurements":("track_id","build_id"),
    "tensile_measurements":("specimen_id",),
}


def generate(directory):
    directory.mkdir(parents=True,exist_ok=True)
    for name,fields in SCHEMA.items():
        with (directory/f"{name}.csv").open("x",newline="",encoding="utf-8") as f:
            csv.writer(f).writerow(fields)


def read(directory):
    tables = {}
    for name in SCHEMA:
        with (directory/f"{name}.csv").open(newline="",encoding="utf-8-sig") as f:
            rows = csv.DictReader(f)
            if tuple(rows.fieldnames or ()) != SCHEMA[name]:
                raise ValueError(f"{name}: unrecognized header")
            records={}
            for row in rows:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"{name}:{rows.line_num}: wrong number of columns")
                identity=row[KEY[name]].strip()
                if not identity or identity in records:
                    raise ValueError(f"{name}:{rows.line_num}: empty or duplicate ID")
                records[identity]=row
            tables[name] = records
    return tables


def validate(directory):
    tables=read(directory)
    grouped={}
    for recipe,row in tables["recipes"].items():
        if row["role"] not in ROLES:
            raise ValueError(f"{recipe}: invalid role")
        if row["feed_measured_g_min"] and row["feed_measured_g_min"]!="UNKNOWN" and row["feed_calibration_id"] in ("","UNKNOWN"):
            raise ValueError(f"{recipe}: mass flow needs a measurement or calibration ID")
    measurement_ids=set()
    for table,records in tables.items():
        for identity,row in records.items():
            for column,parent in FOREIGN.items():
                if column!=KEY[table] and row.get(column) and row[column] not in tables[parent]:
                    raise ValueError(f"{table}/{identity}: unknown {column}")
            if table in PARENTS and not any(row[col] for col in PARENTS[table]):
                raise ValueError(f"{table}/{identity}: missing measurement or manufacturing parent")
            if table in ("builds","tracks"):
                recipe,group=row["recipe_id"],row["independence_group"]
                if not recipe or group in ("","UNKNOWN"):
                    raise ValueError(f"{table}/{identity}: recipe and independence group required")
                planned_role=tables["recipes"][recipe]["role"]
                role=row["use_role"] or planned_role
                if role!=planned_role and (planned_role,role)!=("DEV","PROSPECTIVE_BLOCK_REFERENCE"):
                    raise ValueError(f"{identity}: incompatible manufacturing role")
                key=grouped.setdefault(group,role)
                # The two sealed roles can share a prospective grouping.
                if (role=="DEV") != (key=="DEV"):
                    raise ValueError(f"{identity}: manufacturing group crosses DEV and prospective")
                if table=="tracks" and row["build_id"]:
                    build=tables["builds"][row["build_id"]]
                    parent_role=build["use_role"] or planned_role
                    if (recipe,group,role)!=(build["recipe_id"],build["independence_group"],parent_role):
                        raise ValueError(f"{identity}: track/build recipe or group mismatch")
            if "measurement_id" in row:
                if identity in measurement_ids:
                    raise ValueError(f"{identity}: measurement ID reused")
                measurement_ids.add(identity)
            if table=="hardness_measurements":
                if row["hv_value"] and row["hv_value"]!="UNKNOWN" and row["load_kgf"] in ("","UNKNOWN"):
                    raise ValueError(f"{identity}: a hardness value needs a known load")
                parent_build=row["build_id"]
                if row["track_id"]:
                    track_build=tables["tracks"][row["track_id"]]["build_id"]
                    if (parent_build and parent_build!=track_build) or (row["specimen_id"] and not track_build):
                        raise ValueError(f"{identity}: track and assigned entity mismatch")
                    parent_build=track_build
                if row["specimen_id"] and parent_build and tables["specimens"][row["specimen_id"]]["build_id"]!=parent_build:
                    raise ValueError(f"{identity}: specimen/build mismatch")
            if table=="geometry_measurements":
                if row["track_id"] and row["build_id"] and tables["tracks"][row["track_id"]]["build_id"]!=row["build_id"]:
                    raise ValueError(f"{identity}: geometry track/build mismatch")
                if row["response_id"] in ("DILUTION_AREA","DILUTION_DEPTH") and not row["definition_code"]:
                    raise ValueError(f"{identity}: dilution definition required")
            if table=="tensile_measurements" and row["qc_status"]=="VALID":
                if any(row[k] in ("","UNKNOWN") for k in ("EL_definition","gauge_length_mm","raw_curve_path","raw_curve_sha256","extraction_version")):
                    raise ValueError(f"{identity}: valid tensile record lacks traceability")
                if len(row["raw_curve_sha256"])!=64 or any(c not in "0123456789abcdef" for c in row["raw_curve_sha256"].lower()):
                    raise ValueError(f"{identity}: invalid curve hash format")
    return {name:len(rows) for name,rows in tables.items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["generate","validate"])
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    if args.command=="generate":
        generate(args.directory)
    else:
        print(validate(args.directory))
