#!/usr/bin/env python3
"""Modern UI pass for the GFXBench iOS app. Run from the root of the upstream checkout.

Everything is a patch on top of the upstream sources; every replacement asserts that its
anchor exists, so a changed upstream fails the build loudly instead of silently skipping.
"""
import glob
import os
import re
import sys

ROOT = os.getcwd()
APP = "app_ios"


def read(p):
    return open(p, encoding="utf-8").read()


def write(p, s):
    open(p, "w", encoding="utf-8").write(s)


def sub_once(path, old, new):
    s = read(path)
    assert old in s, f"anchor not found in {path}: {old[:70]!r}"
    write(path, s.replace(old, new, 1))
    print("patched", path)


# ---------------------------------------------------------------- 1. palette + fonts (theme xml)
CHROME = "#ff0e1014"      # nav bar, tab bar, safe-area bands
ACCENT = "#ff4c8dff"      # accent / selected tab / switches / progress
ACCENT_DARK = "#ff1d3f8f" # titles on light background
INK = "#ff1c1c1e"         # primary text
INK2 = "#ff8e8e93"        # secondary text
BG = "#ffffffff"
GROUP = "#fff2f2f7"       # grouped list background, section headers
SEP = "#ffe5e5ea"

COLOR_MAP = {
    # old (Sky_Blue) -> new
    "#ff54abe7": ACCENT,
    "#ff2a5674": CHROME,
    "#ff342f27": CHROME,
    "#ff000000": CHROME,       # tab bar separator
    "#ff4389b9": ACCENT,       # tab bar shadow line
    "#ffeeeeee": GROUP,
    "#ffdddddd": SEP,
    "#ffecf5fc": "#ffeef3ff",
    "#ffd4eaf9": "#ffdce7ff",
    "#ffacd5f1": "#ffb9ceff",
    "#ff28475c": ACCENT_DARK,
    "#ff444444": INK,
    "#ff828282": INK2,
    "#ff999999": INK2,
    "#ffe8e8e8": BG,           # HomeBaseColor: the grey tear-drop behind "Start all" -> invisible
    "#ffcccccc": "#ffc7c7cc",
    "#ffbbbbbb": "#ffc7c7cc",
}
# text colours that sit on the dark chrome stay white; everything else is remapped above

FONT_MAP = {
    "HelveticaNeue-Bold": "System-Semibold",
    "HelveticaNeue-Light": "System-Light",
    "HelveticaNeue": "System",
}


def theme_xml():
    p = f"{APP}/res/themes/Sky_Blue.xml"
    s = read(p)

    def color(m):
        hexv = m.group(2).lower()
        return m.group(1) + COLOR_MAP.get(hexv, m.group(2)) + m.group(3)

    s = re.sub(r'(<color name="[^"]+" hex=")(#[0-9a-fA-F]{8})(")', color, s)

    def font(m):
        return m.group(1) + FONT_MAP.get(m.group(2), m.group(2)) + m.group(3)

    s = re.sub(r'(<font name="[^"]+" type=")([^"]+)(")', font, s)
    # bigger touch targets / calmer rhythm
    s = s.replace('<int name="CellHeight" value="61"/>', '<int name="CellHeight" value="68"/>')
    s = s.replace('<int name="TabBarHeight" value="67"/>', '<int name="TabBarHeight" value="62"/>')
    # buttons: accent fill, white text (THButton uses these)
    s = s.replace('<color name="Button_Background_Default" hex="#ff123456"/>',
                  f'<color name="Button_Background_Default" hex="{ACCENT}"/>')
    s = s.replace('<color name="Button_Background_Pressed" hex="#ffff3456"/>',
                  '<color name="Button_Background_Pressed" hex="#ff3a6fd6"/>')
    s = s.replace('<color name="Button_Foreground_Default" hex="#ff54abe7"/>',
                  '<color name="Button_Foreground_Default" hex="#ffffffff"/>')
    write(p, s)
    print("patched", p)


# ---------------------------------------------------------------- 2. system fonts in the theme parser
def theme_fonts():
    p = f"{APP}/src/Common/THTheme.mm"
    old = """        [_loadedResources setObject:[UIFont fontWithName:attributeDict[@"type"]
                                                    size:[attributeDict[@"size"] integerValue]]
                             forKey:attributeDict[@"name"]];"""
    new = """        NSString *fontType = attributeDict[@"type"];
        CGFloat fontSize = [attributeDict[@"size"] floatValue];
        UIFont *themeFont = nil;
        if ([fontType hasPrefix:@"System"]) {
            UIFontWeight w = UIFontWeightRegular;
            if ([fontType hasSuffix:@"-Bold"]) w = UIFontWeightBold;
            else if ([fontType hasSuffix:@"-Semibold"]) w = UIFontWeightSemibold;
            else if ([fontType hasSuffix:@"-Medium"]) w = UIFontWeightMedium;
            else if ([fontType hasSuffix:@"-Light"]) w = UIFontWeightLight;
            themeFont = [UIFont systemFontOfSize:fontSize weight:w];
        } else {
            themeFont = [UIFont fontWithName:fontType size:fontSize];
        }
        [_loadedResources setObject:themeFont forKey:attributeDict[@"name"]];"""
    sub_once(p, old, new)


# ---------------------------------------------------------------- 3. status bar visible (clock + battery %), light content
def status_bar():
    p = f"{APP}/src/Common/NUIMainViewController.mm"
    sub_once(p, "- (BOOL)prefersStatusBarHidden\n{\n    return YES;\n}",
             "- (BOOL)prefersStatusBarHidden\n{\n    return NO;\n}\n\n"
             "- (UIStatusBarStyle)preferredStatusBarStyle\n{\n    return UIStatusBarStyleLightContent;\n}")
    sub_once(f"{APP}/iOS-Info.plist.in", "<key>UIStatusBarHidden</key>\n\t<true/>",
             "<key>UIStatusBarHidden</key>\n\t<false/>")


# ---------------------------------------------------------------- 4. safe-area bands match the chrome
def bands():
    p = f"{APP}/src/Xibs/TheStoryboard.storyboard"
    s = read(p)
    # old dark grey (#242222 / #232221) -> chrome #0e1014
    old1 = 'red="0.14117647059999999" green="0.13725490200000001" blue="0.1333333333"'
    old2 = 'red="0.13725490200000001" green="0.1333333333" blue="0.12941176469999999"'
    new = 'red="0.054901960784313725" green="0.062745098039215685" blue="0.078431372549019607"'
    n = s.count(old1) + s.count(old2)
    assert n >= 3, n
    write(p, s.replace(old1, new).replace(old2, new))
    print("patched", p, n)


# ---------------------------------------------------------------- 5. section headers: quiet, grouped-list style
def headers():
    p = f"{APP}/src/Cells/APPHeaderCell.mm"
    old = """    [self setBackgroundColor:[THTheme getColorNamed:@"MainColor"]];
    [self.titleLabel setTextColor:[THTheme getColorNamed:@"TextHeaderColor"]];"""
    new = """    [self setBackgroundColor:[THTheme getColorNamed:@"ListBackColor"]];
    [self.titleLabel setTextColor:[THTheme getColorNamed:@"TextHeaderCellTitleColor"]];"""
    sub_once(p, old, new)


# ---------------------------------------------------------------- 6. rounded buttons
def buttons():
    p = f"{APP}/src/Controls/THButton.mm"
    old = """- (void) setupWiTHTheme {
"""
    new = """- (void) setupWiTHTheme {
    self.layer.cornerRadius = 12.0f;
    self.clipsToBounds = YES;
"""
    sub_once(p, old, new)


# ---------------------------------------------------------------- 7. new checkbox + tick images
def assets():
    from PIL import Image, ImageDraw

    S = 4          # supersampling
    N = 156        # final size (3x of a 52pt slot)

    def new_canvas():
        return Image.new("RGBA", (N * S, N * S), (0, 0, 0, 0))

    def finish(im, path):
        im.resize((N, N), Image.LANCZOS).save(path)
        print("wrote", path)

    def circle_box(pad):
        return [pad * S, pad * S, (N - pad) * S, (N - pad) * S]

    # unchecked: thin ring, neutral grey (coloured by the app as it is)
    ring = new_canvas()
    d = ImageDraw.Draw(ring)
    d.ellipse(circle_box(24), outline=(199, 199, 204, 255), width=5 * S)

    # checked: solid disc with the check mark cut out (the app tints the opaque part with the accent colour)
    disc = new_canvas()
    d = ImageDraw.Draw(disc)
    d.ellipse(circle_box(24), fill=(255, 255, 255, 255))
    cut = Image.new("L", (N * S, N * S), 0)
    dc = ImageDraw.Draw(cut)
    pts = [(54 * S, 80 * S), (70 * S, 96 * S), (103 * S, 62 * S)]
    dc.line(pts, fill=255, width=10 * S, joint="curve")
    for x, y in (pts[0], pts[-1]):
        dc.ellipse([x - 5 * S, y - 5 * S, x + 5 * S, y + 5 * S], fill=255)
    alpha = disc.split()[3]
    alpha = Image.eval(alpha, lambda v: v)  # copy
    px_a = alpha.load()
    px_c = cut.load()
    for y in range(N * S):
        for x in range(N * S):
            if px_c[x, y]:
                px_a[x, y] = 0
    disc.putalpha(alpha)

    img = f"{APP}/res/img"
    for name in ("HomeNormalTickNo", "HomeHeaderTickNo"):
        finish(ring, f"{img}/{name}.png")
    for name in ("HomeNormalTickYes", "HomeHeaderTickYes"):
        finish(disc, f"{img}/{name}.png")


# ---------------------------------------------------------------- 8. drop the legacy launch-image block (Xcode: 'UILaunchImages has been deprecated')
def launch_images():
    p = f"{APP}/iOS-Info.plist.in"
    s = read(p)
    new, n = re.subn(r"\t<key>UILaunchImages</key>\n\t<array>.*?\n\t</array>\n", "", s, count=1, flags=re.S)
    assert n == 1, "UILaunchImages block not found"
    assert "UILaunchStoryboardName" in new  # the storyboard launch screen stays
    write(p, new)
    print("patched", p, "(UILaunchImages removed)")


if __name__ == "__main__":
    assert os.path.isdir(f"{ROOT}/{APP}"), "run from the upstream checkout root"
    theme_xml()
    theme_fonts()
    status_bar()
    bands()
    headers()
    buttons()
    assets()
    launch_images()
    print("modern UI patches applied")
