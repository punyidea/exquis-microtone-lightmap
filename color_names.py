COLOR_NAMES = {
    'navy': '#000080', 'maroon': '#800000', 'white': '#FFFFFF', 'black': '#000000',
    'red': '#FF0000', 'green': '#00FF00', 'blue': '#0000FF', 'yellow': '#FFFF00',
    'purple': '#800080', 'orange': '#FFA500', 'pink': '#FFC0CB', 'teal': '#008080',
    'lime': '#00FF00', 'olive': '#808000', 'gray': '#808080', 'silver': '#C0C0C0',
    'brown': '#A52A2A', 'gold': '#FFD700'
}


def hex_to_rgb127(hex_color):
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 3:  # short form e.g. #f00
        hex_color = ''.join(2*c for c in hex_color)
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    return (int(round(r/255*127)), int(round(g/255*127)), int(round(b/255*127)))


def name_to_hex(name):
    if not name:
        return '#000000'
    n = name.strip().lower()
    if n.startswith('#'):
        return n
    return COLOR_NAMES.get(n, '#404040')
