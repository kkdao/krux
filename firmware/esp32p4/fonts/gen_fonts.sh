#!/bin/bash
# Turns the font files under vendor/ into LVGL fonts under out/, with LVGL's
# own converter, and checks them.
#
# Usage: firmware/esp32p4/fonts/gen_fonts.sh
#
# It needs lv_font_conv (https://github.com/lvgl/lv_font_conv). Set
# LV_FONT_CONV to the program if it is not on the PATH.
set -euo pipefail
cd "$(dirname "$0")"
CONV="${LV_FONT_CONV:-lv_font_conv}"

# Latin with the accents Krux's translations use, Vietnamese, Cyrillic, the
# dash, the curly quotes, the bullet, the ellipsis, the bitcoin sign and the
# full block Krux draws its splash with.
LATIN="0x20-0x7E,0xA0-0xFF,0x100-0x17F,0x1A0-0x1B0,0x1EA0-0x1EF9,0x400-0x45F,0x490-0x491,0x2014,0x2018-0x201D,0x2022,0x2026,0x20BF,0x2588"

# The monospace face. JetBrains Mono advances 0.6 of its size, so size 20
# gives the 12 pixel cell Krux's 320 pixel wide screens are laid out on.
mono() {
    local size=$1 cell=$2
    "$CONV" --no-compress --no-prefilter --bpp 4 --format lvgl \
        --force-fast-kern-format --no-kerning --size "$size" \
        --font vendor/JetBrainsMono-Regular.ttf -r "$LATIN" \
        --lv-font-name "krux_mono$size" -o "out/krux_mono$size.c"
    # every glyph must advance exactly one cell, LVGL counts in 1/16 pixel
    local want=$((cell * 16))
    local bad
    bad=$(grep -o '\.adv_w = [0-9]*' "out/krux_mono$size.c" | sort | uniq -c |
        grep -v "adv_w = $want\$" | grep -v 'adv_w = 0$' || true)
    if [ -n "$bad" ]; then
        echo "FAIL: krux_mono$size has glyphs that do not advance $cell pixels:" >&2
        echo "$bad" >&2
        exit 1
    fi
    echo "krux_mono$size: every glyph advances $cell pixels"
}

# The proportional face of the new look, Inter. One LVGL font per weight
# and size the look uses, the same glyphs as the monospace face without
# the full block.
TEXT="${LATIN%,0x2588},0xB7"
prop() {
    local file=$1 size=$2 name=$3
    "$CONV" --no-compress --no-prefilter --bpp 4 --format lvgl \
        --force-fast-kern-format --no-kerning --size "$size" \
        --font "vendor/$file.ttf" -r "$TEXT" \
        --lv-font-name "$name" -o "out/$name.c"
}

mono 20 12
prop Inter-SemiBold 26 krux_hero26
prop Inter-SemiBold 16 krux_title16
prop Inter-SemiBold 20 krux_big20
prop Inter-Medium 14 krux_label14
prop Inter-Regular 12 krux_sub12
prop Inter-Medium 11 krux_small11
# fingerprints, paths and other data inside the new look's pages
prop JetBrainsMono-Regular 13 krux_data13
ls -la out
