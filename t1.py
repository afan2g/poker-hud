coords = [
    ((562,593,99,36),
     (562,629,99,28)),

    ((165,521,99,36),
     (165,557,99,28)),

    ((81,330,99,36),
     (81,366,99,28)),

    ((142,178,99,36),
     (142,212,99,32)),

    ((491,132,99,36),
     (491,168,99,28)),

    ((910,178,99,36),
     (910,214,99,28)),

    ((974,330,99,36),
     (974,366,99,28)),

    ((887,521,99,36),
     (887,558,99,28))]
    
W0 = 1146
H0 = 804

positions = []         # (x_norm, y_norm) for name TL
name_heights = []
stack_heights = []
spacers_px = []

for name, stack in coords:
    x,  y,  w,  h  = name   # name box: x, y, width, height
    xs, ys, ws, hs = stack  # stack box

    xnorm = x / W0          # normalize X by width
    ynorm = y / H0          # normalize Y by height
    positions.append((xnorm, ynorm))

    name_heights.append(h)
    stack_heights.append(hs)

    # vertical gap between name bottom and stack top (in pixels)
    spacer = ys - (y + h)
    spacers_px.append(spacer)

print("positions (x_norm, y_norm):")
for p in positions:
    print(f"({p[0]:.4f}, {p[1]:.4f})")

avg_name_h   = sum(name_heights) / len(name_heights)
avg_stack_h  = sum(stack_heights) / len(stack_heights)
avg_spacer_px = sum(spacers_px) / len(spacers_px)

text_width_h       = coords[0][0][2] / H0       # 99 / 804
name_height_h      = avg_name_h / H0           # 36 / 804
stack_height_h     = avg_stack_h / H0          # ~28.5 / 804
name_stack_spacer_h= avg_spacer_px / H0        # can be ~0, see below

print("\nSuggested Box constants:")
print(f"Box.text_width_h       = {text_width_h:.4f}")
print(f"Box.name_height_h      = {name_height_h:.4f}")
print(f"Box.stack_height_h     = {stack_height_h:.4f}")
print(f"Box.name_stack_spacer_h= {name_stack_spacer_h:.4f}")
print("\nRaw spacers_px:", spacers_px)
