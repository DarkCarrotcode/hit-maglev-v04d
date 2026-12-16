"""Check the ordered pin functions, sourcing and charge-pump wiring on all four channels."""
import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent
board = json.loads(next((root / "EDA").glob("PCB*.json")).read_text(encoding="utf8"))
with (root / "BOM_V04D_ALL.csv").open(encoding="utf-8-sig") as handle:
    parts = {row["Designator"]: row["Supplier Part"] for row in csv.DictReader(handle)}

pads = {}
for component in board["shape"]:
    if component.startswith("LIB~"):
        header, *items = component.split("#@$")
        ref = header.split("~")[6].removeprefix("ggeP_")
        pads[ref] = {int(fields[8]): fields[7] for fields in (item.split("~") for item in items) if fields[0] == "PAD"}

verified = set()
def check(ref, code, *nets):
    assert parts[ref] == code, (ref, parts[ref], code)
    assert pads[ref] == dict(enumerate(nets, 1)), (ref, pads[ref], nets)
    verified.add(ref)

check("J1","C8465","VIN12","GND")
check("D1","C5199108","VM","VIN12")
check("D2","C83846","VM","GND")
check("C1","C338196","VM","GND")
check("C2","C15850","3V3","GND")
check("C3","C28233","VREF","GND")
check("C4","C1710","VM_ADC","GND")
check("J2","C492401","3V3","GND")
check("J3","C492401","MCU_ARM","ARM_RETURN")
check("R1","C17513","ARM_RETURN","ENABLE")
check("R2","C17414","ENABLE","GND")
check("R3","C17414","3V3","VREF")
check("R4","C17513","VREF","GND")
check("R5","C149504","VM","VM_ADC")
check("R6","C17414","VM_ADC","GND")
for n in range(1, 5):
    check(f"U{n}","C1855818",f"DIN1_{n}",f"DIN2_{n}","ENABLE",f"FAULT{n}","VREF",
          f"ISENSE{n}","",f"OUTA{n}","GND",f"OUTB{n}","VM",f"VCP{n}",f"CPH{n}",f"CPL{n}","GND","3V3","GND")
    check(f"J{n+3}","C8465",f"OUTA{n}",f"OUTB{n}")
    check(f"C{n}1","C14663","VM","GND")
    check(f"C{n}2","C1580292","VM","GND")
    check(f"C{n}3","C14663",f"VCP{n}","VM")
    check(f"C{n}4","C21122",f"CPH{n}",f"CPL{n}")
    check(f"C{n}5","C46653",f"IADC{n}","GND")
    check(f"R{n}1","C17408",f"IN1_{n}",f"DIN1_{n}")
    check(f"R{n}2","C17408",f"IN2_{n}",f"DIN2_{n}")
    check(f"R{n}3","C17414","3V3",f"FAULT{n}")
    check(f"R{n}4","C137554",f"ISENSE{n}","GND")
    check(f"R{n}5","C17408",f"ISENSE{n}",f"IADC{n}")
    check(f"R{59+n}","C17414","3V3",f"TEMP{n}")
    check(f"C{59+n}","C28233",f"TEMP{n}","GND")
    check(f"J{39+n}","C492401",f"TEMP{n}","GND")
for i, axis in enumerate(("X","Y","Z","HEIGHT")):
    check(f"J{30+i}","C2937625","3V3",axis+"_IN","GND")
    check(f"R{50+i}","C17513",axis+"_IN",axis+"_ADC")
    check(f"C{50+i}","C1710",axis+"_ADC","GND")
check("J20","C492425",*[f"IN{pin}_{n}" for n in range(1,5) for pin in (1,2)],
      "FAULT1","FAULT2","FAULT3","FAULT4","MCU_ARM","GND","3V3","GND")
check("J21","C492425","IADC1","IADC2","IADC3","IADC4","X_ADC","Y_ADC","Z_ADC","HEIGHT_ADC",
      "TEMP1","TEMP2","TEMP3","TEMP4","VM_ADC","GND","3V3","GND")
assert verified == set(pads) == set(parts)
print(f"Checked all {len(verified)} components and {sum(len(v) for v in pads.values())} pin assignments.")
