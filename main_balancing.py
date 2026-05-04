import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.styles import Border, Side
from openpyxl.utils import get_column_letter
from balancing import mass_forces


#-----------------------------------------------------------------------------------------------------------------------
#                                       0. Definitions (to be modified by user)
#-----------------------------------------------------------------------------------------------------------------------

f_excel = "Balancing_HeatenV16.xlsm"
s_excel = "Balancing"

#-----------------------------------------------------------------------------------------------------------------------
#                                           1. Read data from Excel
#-----------------------------------------------------------------------------------------------------------------------


def units_speed(units):
    return 1 if units == "rpm" else None

def units_number(units):
    return 1 if units == "#" else None

def units_none(units):
    return 1 if units == "-" else None

def units_angle(units):
    fact = None
    if units == "deg":
        fact = np.pi / 180
    elif units == "rad":
        fact = 1
    return fact

def units_mass(units):
    fact = None
    if units == "lb":
        fact = 0.45359237
    elif units == "kg":
        fact = 1
    return fact

def units_length(units):
    fact = None
    if units == "in":
        fact = 0.0254
    elif units == "cm":
        fact = 1e-2
    elif units == "mm":
        fact = 1e-3
    elif units == "m":
        fact = 1
    return fact

def read_scalar(data, indrow, variable, name):
    units = data.iloc[indrow, 1]
    if variable == "speed":
        fact = units_speed(units)
    elif variable == "number":
        fact = units_number(units)
    elif variable == "angle":
        fact = units_angle(units)
    elif variable == "none":
        fact = units_none(units)
    elif variable == "mass":
        fact = units_mass(units)
    elif variable == "length":
        fact = units_length(units)
    else:
        raise ValueError(f"Variable '{variable}' is not supported.")

    if fact is None:
        raise ValueError(f"Units '{units}' for variable '{name}' are not supported.")

    return fact * data.iloc[indrow, 2]


# Read data from Excel
# Table 1
data = pd.read_excel(f_excel, sheet_name=s_excel, usecols="B:D", skiprows=3, nrows=4, header=None)
# Speed
indrow = 0
speed = read_scalar(data, indrow, "speed", "Speed")
# Number of cylinders
indrow = 1
n_cyl = read_scalar(data, indrow, "number", "Number of cylinders")
# Cylinder arrangement
indrow = 2
cyl_arr = read_scalar(data, indrow, "none", "Cylinder arrangement")
# Vee angle
indrow = 3
vee_rad = read_scalar(data, indrow, "angle", "Vee angle")
vee_deg = vee_rad * 180 / np.pi
# Store
eng_conf = {
    "speed": speed,
    "n_cyl": n_cyl,
    "cyl_arr": cyl_arr,
    "vee": vee_deg
}

# Table 2
data = pd.read_excel(f_excel, sheet_name=s_excel, usecols="F:H", skiprows=3, nrows=7, header=None)
# Stroke
indrow = 0
stroke = read_scalar(data, indrow, "length", "Stroke")
# Connecting rod length
indrow = 1
l_conrod = read_scalar(data, indrow, "length", "Conrod length")
# Web radius (CoG)
indrow = 2
r_web = read_scalar(data, indrow, "length", "Web CoG")
# Counterweight radius (CoG)
indrow = 3
r_cw = read_scalar(data, indrow, "length", "Counterweight CoG")
# Distance between main journals
indrow = 4
dist_main_main = read_scalar(data, indrow, "length", "Distance between main journals")
# Distance from main journal to cylinder 1
indrow = 5
dist_main_cyl1 = read_scalar(data, indrow, "length", "Distance from main journal to cylinder 1")
# Distance from main journal to cylinder 2
indrow = 6
dist_main_cyl2 = read_scalar(data, indrow, "length", "Distance from main journal to cylinder 2")
# Store
crankshaft_geo = {
    "stroke": stroke,
    "l_conrod": l_conrod,
    "r_web": r_web,
    "r_cw": r_cw,
    "dist_main_main": dist_main_main,
    "dist_main_cyl1": dist_main_cyl1,
    "dist_main_cyl2": dist_main_cyl2
}

# Table 3
data = pd.read_excel(f_excel, sheet_name=s_excel, usecols="J:L", skiprows=3, nrows=6, header=None)
# Mass of piston
indrow = 0
mass_piston = read_scalar(data, indrow, "mass", "Piston assembly mass")
# Mass of connecting rod small end
indrow = 1
mass_con_se = read_scalar(data, indrow, "mass", "Conrod oscillating mass (small end)")
# Mass of connecting rod big end
indrow = 2
mass_con_be = read_scalar(data, indrow, "mass", "Conrod rotating mass (big end)")
# Mass of crank pin
indrow = 3
mass_pin = read_scalar(data, indrow, "mass", "Crank pin mass")
# Mass of web
indrow = 4
mass_web = read_scalar(data, indrow, "mass", "Web mass")
# Mass of counterweight
indrow = 5
mass_cw = read_scalar(data, indrow, "mass", "Counterweight mass")
# Store
masses = {
    "mass_piston": mass_piston,
    "mass_con_se": mass_con_se,
    "mass_con_be": mass_con_be,
    "mass_pin": mass_pin,
    "mass_web": mass_web,
    "mass_cw": mass_cw
}

# Table 4
n_throw = n_cyl // 2 if cyl_arr == "Vee" else n_cyl
throw_info = pd.read_excel(
    f_excel, sheet_name=s_excel, usecols=range(13, 13 + n_throw + 1), skiprows=3, header=None
).dropna(how="all")
case_number = throw_info.iloc[:, 0].to_numpy()
throw_angles_mat = throw_info.iloc[:, 1:].to_numpy()
# Check case_number doesn't have repeated ids
if len(case_number) != len(set(case_number)):
    raise ValueError("Case number column has repeated ids.")
# Transpose throw_angles_mat
throw_angles_mat = throw_angles_mat.T


#-----------------------------------------------------------------------------------------------------------------------
#                                           2. Calculate mass forces
#-----------------------------------------------------------------------------------------------------------------------

# Calculate
phi = np.arange(0, 360, 1)  # deg
ratio_r, fry, frz, mry, mrz, harm_ord, foy, foz, moy, moz = mass_forces(
    eng_conf, crankshaft_geo, masses, throw_angles_mat, phi
)

# Rotating force and moment
fr = np.sqrt(fry ** 2 + frz ** 2)
mr = np.sqrt(mry ** 2 + mrz ** 2)


#-----------------------------------------------------------------------------------------------------------------------
#                                           3. Print results in Excel
#-----------------------------------------------------------------------------------------------------------------------

def write_column(data, col, num_format, start_row=3):
    for i, val in enumerate(data, start=start_row):
        cell = ws.cell(row=i, column=col, value=val)
        cell.number_format = num_format

wb = Workbook()
ws = wb.active
ws.title = "Results"

titles = [
    "Case number",
    "Balancing ratio",
    "F_r (N)", "M_r (Nmm)",
    "F_o 1H (N)", "F_o 1V (N)", "M_o 1H (N)", "M_o 1V (N)",
    "F_o 2H (N)", "F_o 2V (N)", "M_o 2H (N)", "M_o 2V (N)",
    "F_o 4H (N)", "F_o 4V (N)", "M_o 4H (N)", "M_o 4V (N)",
    "F_o 6H (N)", "F_o 6V (N)", "M_o 6H (N)", "M_o 6V (N)",
    "F_o 8H (N)", "F_o 8V (N)", "M_o 8H (N)", "M_o 8V (N)"
]


# Headers
start_row = 2
for indtit, tit in enumerate(titles):
    ws.cell(row=2, column=start_row + indtit, value=tit)
    ws.column_dimensions[get_column_letter(2 + indtit)].width = 13
# Format force/moments
format_fm = "0.0E+0"
# Print columns
write_column(case_number, 2, "0")
write_column(ratio_r, 3, "0.00")
write_column(np.max(np.abs(fr), axis=0), 4, format_fm)
write_column(np.max(np.abs(mr), axis=0) * 1e3, 5, format_fm)
write_column(np.max(np.abs(foy[0, :, :]), axis=0), 6, format_fm)
write_column(np.max(np.abs(foz[0, :, :]), axis=0), 7, format_fm)
write_column(np.max(np.abs(moy[0, :, :]) * 1e3, axis=0), 8, format_fm)
write_column(np.max(np.abs(moz[0, :, :]) * 1e3, axis=0), 9, format_fm)
write_column(np.max(np.abs(foy[1, :, :]), axis=0), 10, format_fm)
write_column(np.max(np.abs(foz[1, :, :]), axis=0), 11, format_fm)
write_column(np.max(np.abs(moy[1, :, :]) * 1e3, axis=0), 12, format_fm)
write_column(np.max(np.abs(moz[1, :, :]) * 1e3, axis=0), 13, format_fm)
write_column(np.max(np.abs(foy[3, :, :]), axis=0), 14, format_fm)
write_column(np.max(np.abs(foz[3, :, :]), axis=0), 15, format_fm)
write_column(np.max(np.abs(moy[3, :, :]) * 1e3, axis=0), 16, format_fm)
write_column(np.max(np.abs(moz[3, :, :]) * 1e3, axis=0), 17, format_fm)
write_column(np.max(np.abs(foy[5, :, :]), axis=0), 18, format_fm)
write_column(np.max(np.abs(foz[5, :, :]), axis=0), 19, format_fm)
write_column(np.max(np.abs(moy[5, :, :]) * 1e3, axis=0), 20, format_fm)
write_column(np.max(np.abs(moz[5, :, :]) * 1e3, axis=0), 21, format_fm)
write_column(np.max(np.abs(foy[7, :, :]), axis=0), 22, format_fm)
write_column(np.max(np.abs(foz[7, :, :]), axis=0), 23, format_fm)
write_column(np.max(np.abs(moy[7, :, :]) * 1e3, axis=0), 24, format_fm)
write_column(np.max(np.abs(moz[7, :, :]) * 1e3, axis=0), 25, format_fm)


# Center
centered = Alignment(horizontal="center", vertical="center", wrap_text=True)
for row in ws.iter_rows():
    for cell in row:
        if cell.value is not None:
            cell.alignment = centered

# Borders
white_side = Side(style="thin", color="FFFFFF")
black_side = Side(style="thin", color="000000")
white_border = Border(left=white_side, right=white_side, top=white_side, bottom=white_side)
n_comb = len(ratio_r)
last_row = start_row + n_comb
last_col = 2 + len(titles) - 1
for r in range(2, last_row + 1):
    for c in range(2, last_col + 1):
        ws.cell(r, c).border = white_border
def set_outer_border(ws, row1, col1, row2, col2, side):
    for r in range(row1, row2 + 1):
        for c in range(col1, col2 + 1):
            cell = ws.cell(r, c)
            left = cell.border.left
            right = cell.border.right
            top = cell.border.top
            bottom = cell.border.bottom
            if c == col1:
                left = side
            if c == col2:
                right = side
            if r == row1:
                top = side
            if r == row2:
                bottom = side
            cell.border = Border(left=left, right=right, top=top, bottom=bottom)
# Outer border
set_outer_border(ws, 2, 2, last_row, last_col, black_side)
set_outer_border(ws, 2, 2, 2, last_col, black_side)

# Save
wb.save("Results.xlsx")

