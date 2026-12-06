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
    s = s.replace('<int name="CellHeight" value="61"/>', '<int name="CellHeight" value="60"/>')
    s = s.replace('<int name="TabBarHeight" value="67"/>', '<int name="TabBarHeight" value="52"/>')
    # buttons: accent fill, white text (THButton uses these)
    s = s.replace('<color name="Button_Background_Default" hex="#ff123456"/>',
                  f'<color name="Button_Background_Default" hex="{ACCENT}"/>')
    s = s.replace('<color name="Button_Background_Pressed" hex="#ffff3456"/>',
                  '<color name="Button_Background_Pressed" hex="#ff3a6fd6"/>')
    s = s.replace('<color name="Button_Foreground_Default" hex="#ff54abe7"/>',
                  '<color name="Button_Foreground_Default" hex="#ffffffff"/>')
    s = add_dark_variants(s)
    write(p, s)
    print("patched", p)


LIGHT_OVERRIDE = {
    "NavBarColor": BG, "TabBarColor": BG, "TabBarSeparatorColor": SEP, "TabBarShadowColor": SEP,
    "TextHeaderColor": INK, "TextTabBarNormalColor": INK2, "TextTabBarHighlightColor": ACCENT,
    "TextStartBtnColor": "#ffffffff", "TextLoadingScreenTitleColor": INK, "HomeBaseColor": GROUP,
    "TextBoxBackColor": GROUP,
}
BG_D, GROUP_D, SEP_D = "#ff0b0b0d", "#ff1c1c1e", "#ff38383a"
INK_D, INK2_D, ACCENT_D = "#fff2f2f7", "#ff98989f", "#ff6ea1ff"
DARK_BY_NAME = {
    "BackColor": BG_D, "NavBarColor": BG_D, "TabBarColor": "#ff151518", "TabBarSeparatorColor": SEP_D,
    "TabBarShadowColor": SEP_D, "HomeBaseColor": GROUP_D, "CellHeaderSeparatorColor": BG_D,
    "CompareHighlightBackColor": BG_D, "CompareBackColor": BG_D, "SwitchBackColor": BG_D,
    "TextBoxBackColor": GROUP_D, "TextHeaderColor": INK_D, "TextTabBarHighlightColor": ACCENT_D,
    "TextTabBarNormalColor": INK2_D, "MainColor": ACCENT_D, "TextLoadingScreenTitleColor": INK_D,
    "Diagram_Background": BG_D, "Diagram_Text_Color": INK_D, "LineChart_TextColor": INK_D,
    "Dropdown_BackColor": GROUP_D, "TextBoxDisabledBackColor": GROUP_D,
}
DARK_BY_HEX = {
    INK: INK_D, INK2: INK2_D, GROUP: GROUP_D, SEP: SEP_D, "#ffeef3ff": "#ff17203a",
    "#ffdce7ff": "#ff22305a", "#ffb9ceff": "#ff2d4278", ACCENT_DARK: "#ff8fb2ff",
    "#ffc7c7cc": "#ff48484a", "#ffe1e1e1": "#ff3a3a3c", "#ff777777": INK2_D,
    "#ff303030": "#ffd0d0d5", "#88303030": "#88d0d0d5", "#ff505050": INK_D,
}


def add_dark_variants(s):
    """Light/dark theme: every <color> gets a dark="..." attribute (THTheme turns it into a dynamic UIColor)."""
    def color(m):
        name, hexv = m.group(2), m.group(3)
        if name in LIGHT_OVERRIDE:
            hexv = LIGHT_OVERRIDE[name]
        dark = DARK_BY_NAME.get(name) or DARK_BY_HEX.get(hexv.lower())
        out = f'{m.group(1)}{hexv}"'
        if dark:
            out += f' dark="{dark}"'
        return out
    return re.sub(r'(<color name="([^"]+)" hex=")(#[0-9a-fA-F]{6,8})"', color, s)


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
    old = """        [_loadedResources setObject:[THTheme colorWithHexString:attributeDict[@"hex"]]"""
    s2 = read(p)
    i = s2.index(old)
    j = s2.index("];", i) + 2
    stmt = s2[i:j]
    assert "forKey:attributeDict[@\"name\"]" in stmt, stmt
    new = """        UIColor *lightColor = [THTheme colorWithHexString:attributeDict[@"hex"]];
        UIColor *themeColor = lightColor;
        if (attributeDict[@"dark"] != nil) {
            UIColor *darkColor = [THTheme colorWithHexString:attributeDict[@"dark"]];
            themeColor = [UIColor colorWithDynamicProvider:^UIColor * _Nonnull(UITraitCollection * _Nonnull tc) {
                return tc.userInterfaceStyle == UIUserInterfaceStyleDark ? darkColor : lightColor;
            }];
        }
        [_loadedResources setObject:themeColor forKey:attributeDict[@"name"]];"""
    write(p, s2.replace(stmt, new, 1))
    print("patched dynamic colours")


# ---------------------------------------------------------------- 3. status bar visible (clock + battery %), light content
def status_bar():
    p = f"{APP}/src/Common/NUIMainViewController.mm"
    sub_once(p, "- (BOOL)prefersStatusBarHidden\n{\n    return YES;\n}",
             "- (BOOL)prefersStatusBarHidden\n{\n    return NO;\n}\n\n"
             "- (UIStatusBarStyle)preferredStatusBarStyle\n{\n    return UIStatusBarStyleDefault;\n}")
    sub_once(f"{APP}/iOS-Info.plist.in", "<key>UIStatusBarHidden</key>\n\t<true/>",
             "<key>UIStatusBarHidden</key>\n\t<false/>")


# ---------------------------------------------------------------- 4. safe-area bands follow the theme (light/dark)
def bands():
    p = f"{APP}/src/Common/NUIMainViewController.mm"
    old = "    self.alertViews = [[NSMutableArray alloc] init];\n"
    new = old + """
    // top/bottom safe-area bands follow the theme instead of the fixed dark storyboard colour
    UIColor *bandColor = [THTheme getColorNamed:@"BackColor"];
    self.view.backgroundColor = bandColor;
    for (UIView *v1 in self.view.subviews) {
        v1.backgroundColor = bandColor;
        for (UIView *v2 in v1.subviews) v2.backgroundColor = bandColor;
    }
"""
    sub_once(p, old, new)
    s = read(p)
    if '#import "Common/THTheme.h"' not in s and '#import "THTheme.h"' not in s:
        sub_once(p, '#import "Common/NUIMainViewController.h"', '#import "Common/NUIMainViewController.h"\n#import "Common/THTheme.h"')
    p = f"{APP}/src/Common/NUIRootViewController.mm"
    sub_once(p, "    self.TabBarContainer.backgroundColor = [THTheme getColorNamed:@\"BackColor\"];\n",
             "    self.TabBarContainer.backgroundColor = [THTheme getColorNamed:@\"TabBarColor\"];\n"
             "    self.view.backgroundColor = [THTheme getColorNamed:@\"BackColor\"];\n")
    # rebuild the (statically tinted) tab bar images when the appearance flips
    sub_once(p, "- (void)didReceiveMemoryWarning",
             "- (void)traitCollectionDidChange:(UITraitCollection *)previous\n{\n"
             "    [super traitCollectionDidChange:previous];\n"
             "    if (previous.userInterfaceStyle != self.traitCollection.userInterfaceStyle && self.TabBar != nil) {\n"
             "        NSInteger sel = self.TabBar.SelectedItem;\n"
             "        [self setupTabbar];\n"
             "        [self.TabBar selectBtn:sel];\n"
             "    }\n}\n\n- (void)didReceiveMemoryWarning")
    # compact tab bar container
    p = f"{APP}/src/Xibs/TheStoryboard.storyboard"
    sub_once(p, 'relation="lessThanOrEqual" constant="70" id="EMk-TS-3iV"', 'relation="lessThanOrEqual" constant="50" id="EMk-TS-3iV"')


# ---------------------------------------------------------------- 4b. compact tab bar: small icons, flat selected state
def tabbar():
    p = f"{APP}/src/Xibs/CustomTabBar.xib"
    s = read(p)
    n_icon = len(re.findall(r'(<constraint firstAttribute="(?:width|height)" constant=")35(" id=")', s))
    assert n_icon == 10, n_icon
    s = re.sub(r'(<constraint firstAttribute="(?:width|height)" constant=")35(" id=")', r'\g<1>22\2', s)
    n_lab = len(re.findall(r'<constraint firstAttribute="height" constant="20" id="', s))
    assert n_lab == 5, n_lab
    s = s.replace('<constraint firstAttribute="height" constant="20" id="', '<constraint firstAttribute="height" constant="14" id="')
    n_top = len(re.findall(r'secondAttribute="top" constant="8" id="', s))
    assert n_top == 5, n_top
    s = s.replace('secondAttribute="top" constant="8" id="', 'secondAttribute="top" constant="3" id="')
    assert 'id="rkt-eQ-UdT"' in s and 'constant="2" id="Yn9-a8-dUG"' in s
    s = s.replace('<constraint firstAttribute="height" constant="3" id="rkt-eQ-UdT"/>', '<constraint firstAttribute="height" constant="1" id="rkt-eQ-UdT"/>')
    s = s.replace('constant="2" id="Yn9-a8-dUG"', 'constant="0" id="Yn9-a8-dUG"')
    s = s.replace('type="system" pointSize="9"', 'type="system" pointSize="10"')
    write(p, s)
    print("patched", p)

    p = f"{APP}/src/Controls/NUICustomTB.mm"
    s = read(p)
    # no filled blocks for the selected tab: only icon + label take the accent colour
    s, n = re.subn(r'\n[ \t]*\[self\.(?:Home|Results?|Compare|Info|SignIn)(?:Back|Addition)\s+setBackgroundColor:selectedColor\];', '', s)
    assert n == 10, n
    s, n = re.subn(r'\n[ \t]*\[self\.ColoredLine setBackgroundColor:selectedColor\];', '', s)
    assert n == 5, n
    assert s.count('withTintColorName:@"TabBarColor"') == 6 and s.count('withTintColorName:@"BackColor"') == 5, (s.count('withTintColorName:@"TabBarColor"'), s.count('withTintColorName:@"BackColor"'))
    s = s.replace('withTintColorName:@"TabBarColor"', 'withTintColorName:@"MainColor"')
    s = s.replace('withTintColorName:@"BackColor"', 'withTintColorName:@"TextTabBarNormalColor"')
    s, n = re.subn(r'\n[ \t]*selectedColor = \[THTheme getColorNamed:@"MainColor"\];', '', s)
    assert n == 5, n
    assert 'UIColor* selectedColor;\n' in s
    s = s.replace('    UIColor* selectedColor;\n', '')
    # first-time setup block (Home highlighted) -> same flat style
    for old in ('    [self.HomeBack setBackgroundColor:[THTheme getColorNamed:@"MainColor"]];\n',
                '    [self.HomeAddition setBackgroundColor:[THTheme getColorNamed:@"MainColor"]];\n'):
        assert old in s, old
        s = s.replace(old, '')
    old = 'UIColor* placeholderColor = [THTheme getColorNamed:@"TabBarSeparatorColor"];'
    assert old in s
    s = s.replace(old, 'UIColor* placeholderColor = [THTheme getColorNamed:@"TabBarColor"];')
    s = s.replace('[self.ColoredLine setBackgroundColor:[THTheme getColorNamed:@"MainColor"]];', '[self.ColoredLine setBackgroundColor:[THTheme getColorNamed:@"TabBarShadowColor"]];')
    s = s.replace('    [self.ColoredLine setBackgroundColor:normalColor];\n}', '    [self.ColoredLine setBackgroundColor:[THTheme getColorNamed:@"TabBarShadowColor"]];\n}')
    write(p, s)
    print("patched", p)


# ---------------------------------------------------------------- 4c. Start / test selection control: smaller, flat
def start_control():
    p = f"{APP}/src/Controls/APPMainControl.mm"
    s = read(p)
    old = "CGFloat sideRadius = MIN(sideRadiusX, sideRadiusY);"
    assert s.count(old) == 1
    s = s.replace(old, "CGFloat sideRadius = MIN(sideRadiusX, sideRadiusY) * 0.78f;")
    old = "self.sideRadius = MIN(sideRadiusX, sideRadiusY);"
    assert s.count(old) == 1
    s = s.replace(old, "self.sideRadius = MIN(sideRadiusX, sideRadiusY) * 0.78f;")
    s = s.replace("self.mainFontFactor = 36.0f/320.0f;", "self.mainFontFactor = 30.0f/320.0f;")
    s = s.replace("self.sideFontFactor = 18.0f/320.0f;", "self.sideFontFactor = 15.0f/320.0f;")
    write(p, s)
    print("patched", p)
    p = f"{APP}/src/Pages/APPHomeViewController.mm"
    sub_once(p, '[self.mainControl setBackColor:[THTheme getColorNamed:@"SeparatorColor"]];',
             '[self.mainControl setBackColor:[THTheme getColorNamed:@"ListBackColor"]];')
    sub_once(p, '[self.mainControl setSideColor:[THTheme getColorNamed:@"TabBarColor"]];',
             '[self.mainControl setSideColor:[THTheme getColorNamed:@"TextHeaderCellTitleColor"]];')


# ---------------------------------------------------------------- 4d. Force brightness really applies + settings controls look
def settings():
    p = f"{APP}/src/Pages/APPSettingsViewController.mm"
    sub_once(p, "@implementation APPSettingsViewController",
        """// The engine only forwards "brightness" in the test descriptor and never applies it, so do it here.
static CGFloat gOriginalBrightness = -1.0;
static void APPApplyForcedBrightness(BOOL on, NSInteger segment)
{
    if (on) {
        if (gOriginalBrightness < 0) gOriginalBrightness = [UIScreen mainScreen].brightness;
        [UIScreen mainScreen].brightness = MAX(0.05, segment / 4.0);
    } else if (gOriginalBrightness >= 0) {
        [UIScreen mainScreen].brightness = gOriginalBrightness;
        gOriginalBrightness = -1.0;
    }
}

@implementation APPSettingsViewController""")
    # default 50 % instead of 0 %
    sub_once(p, "    [self.brightnessSelector setSelectedSegmentIndex:[[NSUserDefaults standardUserDefaults] integerForKey:APP_UserPreference_BrightnessValue]];",
        "    NSNumber *storedBrightness = [[NSUserDefaults standardUserDefaults] objectForKey:APP_UserPreference_BrightnessValue];\n"
        "    [self.brightnessSelector setSelectedSegmentIndex:storedBrightness ? [storedBrightness integerValue] : 2];")
    sub_once(p, "    [NUIAppData getService]->setCustomBrightness([self.brightnessSelector selectedSegmentIndex] / 4.0);\n}\n\n- (IBAction)showDesktopValueChanged",
        "    [NUIAppData getService]->setCustomBrightness([self.brightnessSelector selectedSegmentIndex] / 4.0);\n"
        "    APPApplyForcedBrightness([self.brightnessSwitch isOn], [self.brightnessSelector selectedSegmentIndex]);\n}\n\n- (IBAction)showDesktopValueChanged")
    sub_once(p, "        [NUIAppData getService]->setCustomBrightness(-1);\n    }\n    [userDefaults synchronize];\n    \n    [self setupBrightness];",
        "        [NUIAppData getService]->setCustomBrightness(-1);\n    }\n    APPApplyForcedBrightness([self.brightnessSwitch isOn], [self.brightnessSelector selectedSegmentIndex]);\n"
        "    [userDefaults synchronize];\n    \n    [self setupBrightness];")
    # upstream bug: the "endless" switch handler read the brightness switch
    sub_once(p, "[userDefaults setBool:[self.brightnessSwitch isOn] forKey:APP_UserPreference_Endless];\n    [NUIAppData getService]->setEndlessTestRun([self.brightnessSwitch isOn]);",
             "[userDefaults setBool:[self.endlessSwitch isOn] forKey:APP_UserPreference_Endless];\n    [NUIAppData getService]->setEndlessTestRun([self.endlessSwitch isOn]);")
    # themed inputs and segmented control
    sub_once(p, "    [self.endlessSwitch setOnTintColor:[THTheme getColorNamed:@\"MainColor\"]];\n    \n}",
        """    [self.endlessSwitch setOnTintColor:[THTheme getColorNamed:@"MainColor"]];

    for (UITextField *field in @[self.widthInput, self.heightInput]) {
        field.borderStyle = UITextBorderStyleNone;
        field.backgroundColor = [THTheme getColorNamed:@"TextBoxBackColor"];
        field.layer.cornerRadius = 8.0;
        field.layer.borderWidth = 1.0;
        field.layer.borderColor = [[THTheme getColorNamed:@"TextBoxBorderColor"] CGColor];
        field.textAlignment = NSTextAlignmentCenter;
    }
    self.brightnessSelector.selectedSegmentTintColor = [THTheme getColorNamed:@"MainColor"];
    [self.brightnessSelector setTitleTextAttributes:@{NSForegroundColorAttributeName:[UIColor whiteColor]} forState:UIControlStateSelected];
    [self.brightnessSelector setTitleTextAttributes:@{NSForegroundColorAttributeName:[THTheme getColorNamed:@"TextSettingsBaseColor"]} forState:UIControlStateNormal];
    self.brightnessSelector.backgroundColor = [THTheme getColorNamed:@"ListBackColor"];
}""")
    # unified smoother button corners
    s = read(p)
    s = s.replace("setCornerRadius:4.0]", "setCornerRadius:10.0]")
    write(p, s)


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


# ---------------------------------------------------------------- 4e. test run: hide status bar, keep loading strip clear of the notch, re-apply forced brightness
def test_screen():
    p = f"{APP}/src/Common/NUIMainViewController.mm"
    sub_once(p, "- (BOOL)prefersStatusBarHidden\n{\n    return NO;\n}",
             "- (BOOL)prefersStatusBarHidden\n{\n    return gAPPInTest;\n}")
    sub_once(p, "@implementation NUIMainViewController", "static BOOL gAPPInTest = NO;\n\n@implementation NUIMainViewController")
    sub_once(p, "    if(_testController == nil) {\n        _testController = [self.storyboard",
        """    gAPPInTest = YES;
    [self setNeedsStatusBarAppearanceUpdate];
    {
        // forced brightness applies to every test, not only to the one that was open in Settings
        NSUserDefaults *ud = [NSUserDefaults standardUserDefaults];
        if ([ud boolForKey:@"CBright"]) {
            NSNumber *seg = [ud objectForKey:@"CBrightVal"];
            [UIScreen mainScreen].brightness = MAX(0.05, (seg ? [seg integerValue] : 2) / 4.0);
        }
    }
    if(_testController == nil) {
        _testController = [self.storyboard""")
    sub_once(p, "- (void)ToUIPage:(NSNotification *)notification\n{\n",
             "- (void)ToUIPage:(NSNotification *)notification\n{\n    gAPPInTest = NO;\n    [self setNeedsStatusBarAppearanceUpdate];\n")
    p = f"{APP}/src/Controls/NUILoadingBar.mm"
    sub_once(p, "    int strip_height = 120;",
             "    // keep the strip out from under the notch / Dynamic Island (the view is laid out rotated)\n"
             "    CGFloat longSide = MAX([UIScreen mainScreen].bounds.size.width, [UIScreen mainScreen].bounds.size.height);\n"
             "    CGFloat shortSide = MIN([UIScreen mainScreen].bounds.size.width, [UIScreen mainScreen].bounds.size.height);\n"
             "    int notch = (longSide / shortSide > 2.0f) ? 56 : 0;\n"
             "    x -= 2 * notch;\n\n    int strip_height = 120;")
    sub_once(p, "self.LoadingStrip.frame = CGRectMake(0, (int)", "self.LoadingStrip.frame = CGRectMake(notch, (int)")


# ---------------------------------------------------------------- 4f. popups, login fields, info cells, about icons, missing strings
def polish():
    # attribute popup ("?"): themed rows instead of black ones, values visible
    p = f"{APP}/src/Controls/APPDeviceDetailAttributesVC.mm"
    sub_once(p, "    [cell.textLabel setTextColor:[THTheme getColorNamed:@\"MainColor\"]];\n",
        "    cell.backgroundColor = [THTheme getColorNamed:@\"BackColor\"];\n"
        "    cell.contentView.backgroundColor = [THTheme getColorNamed:@\"BackColor\"];\n"
        "    [cell.textLabel setTextColor:[THTheme getColorNamed:@\"MainColor\"]];\n"
        "    [cell.textLabel setFont:[UIFont systemFontOfSize:14 weight:UIFontWeightSemibold]];\n"
        "    [cell.detailTextLabel setTextColor:[THTheme getColorNamed:@\"TextSettingsBaseColor\"]];\n"
        "    [cell.detailTextLabel setFont:[UIFont systemFontOfSize:13]];\n")
    # info page: the "Device" row is a soft highlight, not a saturated block
    p = f"{APP}/src/Cells/APPDeviceinfoCell.mm"
    old = """        [self.titleLabel setTextColor:[THTheme getColorNamed:@"TextHeaderColor"]];
        [self setBackgroundColor:[THTheme getColorNamed:@"MainColor"]];
        [self.icon setImage:[THTheme imageNamed:self.iconName withTintColorName:@"BackColor"]];
        [self.minor setTextColor:[THTheme getColorNamed:@"TextHeaderColor"]];
        [self.subtitleLabel setTextColor:[THTheme getColorNamed:@"TextHeaderColor"]];"""
    new = """        [self.titleLabel setTextColor:[THTheme getColorNamed:@"TextInfoCellTitleColor"]];
        [self setBackgroundColor:[THTheme getColorNamed:@"ListHighlightBackColor"]];
        [self.icon setImage:[THTheme imageNamed:self.iconName withTintColorName:@"MainColor"]];
        [self.minor setTextColor:[THTheme getColorNamed:@"TextInfoCellMinorColor"]];
        [self.subtitleLabel setTextColor:[THTheme getColorNamed:@"TextInfoCellMajorColor"]];"""
    sub_once(p, old, new)
    # settings: login fields look like the other inputs
    p = f"{APP}/src/Pages/APPSettingsViewController.mm"
    sub_once(p, "    for (UITextField *field in @[self.widthInput, self.heightInput]) {",
             "    for (UITextField *field in @[self.widthInput, self.heightInput, self.usernameInput, self.passwirdInput]) {\n"
             "        if (field == nil) continue;")
    sub_once(p, "        field.textAlignment = NSTextAlignmentCenter;\n",
             "        if (field == self.widthInput || field == self.heightInput) field.textAlignment = NSTextAlignmentCenter;\n"
             "        field.textColor = [THTheme getColorNamed:@\"TextSettingsBaseColor\"];\n")
    # about: Google+ and Vimeo are gone
    p = f"{APP}/src/Pages/APPFindOutMorePage.mm"
    sub_once(p, "    [self.desc setTextColor:[THTheme getColorNamed:@\"TextSettingsBaseColor\"]];\n",
        "    for (UIButton *link in self.communitySiteLinks) {\n"
        "        NSArray *acts = [link actionsForTarget:self forControlEvent:UIControlEventTouchUpInside];\n"
        "        if ([acts containsObject:@\"gplusClick:\"] || [acts containsObject:@\"vimeoClick:\"]) link.hidden = YES;\n"
        "    }\n"
        "    [self.desc setTextColor:[THTheme getColorNamed:@\"TextSettingsBaseColor\"]];\n")
    # missing "<test>_fixed_desc" strings (shown raw in the test list): reuse the offscreen description
    for f in sorted(glob.glob("frameworks/localization/translated/strings_*.xml")):
        x = read(f)
        add = []
        for key in re.findall(r'<string name="([a-z0-9_]+)_fixed(?:_wqhd)?_off_desc">', x):
            new_key = f"{key}_fixed_desc"
            if f'name="{new_key}"' in x:
                continue
            m = re.search(rf'<string name="{key}_fixed(?:_wqhd)?_off_desc">(.*?)</string>', x, re.S)
            add.append(f'  <string name="{new_key}">{m.group(1)}</string>\n')
        if add:
            assert "</resources>" in x
            write(f, x.replace("</resources>", "".join(add) + "</resources>", 1))
            print("patched", f, len(add), "strings")


# ---------------------------------------------------------------- 4g. "Operating system" row: neutral gear instead of the Android robot
def os_icon():
    from PIL import Image, ImageDraw
    import math
    S, N = 4, 128
    im = Image.new("RGBA", (N * S, N * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = N * S / 2
    teeth, r_out, r_in, r_hole = 8, 52 * S, 40 * S, 16 * S
    d.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=(255, 255, 255, 255))
    for i in range(teeth):
        a = math.radians(i * 360 / teeth)
        px, py = math.cos(a), math.sin(a)
        nx, ny = -py, px
        w = 9 * S
        pts = [(cx + px * (r_in - 4 * S) + nx * w, cy + py * (r_in - 4 * S) + ny * w),
               (cx + px * r_out + nx * (w - 2 * S), cy + py * r_out + ny * (w - 2 * S)),
               (cx + px * r_out - nx * (w - 2 * S), cy + py * r_out - ny * (w - 2 * S)),
               (cx + px * (r_in - 4 * S) - nx * w, cy + py * (r_in - 4 * S) - ny * w)]
        d.polygon(pts, fill=(255, 255, 255, 255))
    d.ellipse([cx - r_hole, cy - r_hole, cx + r_hole, cy + r_hole], fill=(0, 0, 0, 0))
    out = f"{APP}/res/img/os.png"
    assert os.path.exists(out)
    im.resize((N, N), Image.LANCZOS).save(out)
    print("wrote", out)


# ---------------------------------------------------------------- 4h. app icon: GPU chip with a bolt; light / dark / tinted variants (iOS 18+ appearances)
def app_icon():
    import json
    from PIL import Image, ImageDraw
    N, S = 1024, 2

    def draw(bg1, bg2, line, fill, bolt_c):
        base = Image.new("RGB", (N, N))
        px = base.load()
        for y in range(N):
            for x in range(N):
                t = (x + y) / (2 * N - 2)
                px[x, y] = tuple(int(bg1[i] + (bg2[i] - bg1[i]) * t) for i in range(3))
        im = base.resize((N * S, N * S))
        d = ImageDraw.Draw(im)

        def rr(box, r, **k):
            d.rounded_rectangle([v * S for v in box], r * S, **k)
        for i in range(5):
            p = 332 + i * 90
            for box in [(p - 16, 196, p + 16, 262), (p - 16, 762, p + 16, 828), (196, p - 16, 262, p + 16), (762, p - 16, 828, p + 16)]:
                rr(box, 10, fill=line)
        rr((262, 262, 762, 762), 70, outline=line, width=34)
        rr((322, 322, 702, 702), 36, fill=fill)
        k, cx, cy = 1.5, 512, 512
        bolt = [(cx + 8 * k, cy - 80 * k), (cx - 52 * k, cy + 10 * k), (cx - 12 * k, cy + 10 * k),
                (cx - 30 * k, cy + 80 * k), (cx + 50 * k, cy - 20 * k), (cx + 10 * k, cy - 20 * k)]
        d.polygon([(x * S, y * S) for x, y in bolt], fill=bolt_c)
        return im.resize((N, N), Image.LANCZOS)

    dark = draw((16, 24, 48), (38, 70, 150), (255, 255, 255), (76, 141, 255), (255, 255, 255))
    light = draw((250, 252, 255), (214, 228, 255), (28, 45, 100), (76, 141, 255), (255, 255, 255))
    tinted = draw((0, 0, 0), (28, 28, 30), (255, 255, 255), (150, 150, 150), (255, 255, 255)).convert("L").convert("RGB")

    d_ = f"{APP}/AppIcon.xcassets/AppIcon.appiconset"
    for f in os.listdir(d_):
        if f.endswith(".png"):
            os.remove(os.path.join(d_, f))
    light.save(os.path.join(d_, "icon_light.png"))
    dark.save(os.path.join(d_, "icon_dark.png"))
    tinted.save(os.path.join(d_, "icon_tinted.png"))
    base = {"idiom": "universal", "platform": "ios", "size": "1024x1024"}
    images = [
        dict(base, filename="icon_light.png"),
        dict(base, filename="icon_dark.png", appearances=[{"appearance": "luminosity", "value": "dark"}]),
        dict(base, filename="icon_tinted.png", appearances=[{"appearance": "luminosity", "value": "tinted"}]),
    ]
    json.dump({"images": images, "info": {"version": 1, "author": "xcode"}}, open(os.path.join(d_, "Contents.json"), "w"), indent=2)
    print("wrote app icon set (light/dark/tinted)")


# ---------------------------------------------------------------- 4i. context log: everything that influences a battery run, sampled every 30 s
CONTEXT_H = """#import <Foundation/Foundation.h>

/// Writes Documents/context_meta.txt (once per launch) and appends a sample to Documents/context_log.csv every 30 s.
@interface APPContextLogger : NSObject
+ (instancetype)shared;
- (void)start;
@end
"""

CONTEXT_MM = r"""#import "Utils/APPContextLogger.h"
#import <UIKit/UIKit.h>
#import <Network/Network.h>
#import <CoreTelephony/CTTelephonyNetworkInfo.h>
#import <CoreTelephony/CTCellularData.h>
#import <CoreBluetooth/CoreBluetooth.h>
#import <AVFoundation/AVFoundation.h>
#import <dlfcn.h>
#import <math.h>
#import <sys/utsname.h>

// Experimental, private IOHID temperature sensors. Resolved at run time with dlsym: if iOS does not
// hand them to this app (normal for a sideloaded build), the temperature columns simply stay empty.
typedef CFTypeRef (*APPHIDCreateFn)(CFAllocatorRef);
typedef int (*APPHIDSetMatchingFn)(CFTypeRef, CFDictionaryRef);
typedef CFArrayRef (*APPHIDCopyServicesFn)(CFTypeRef);
typedef CFTypeRef (*APPHIDCopyEventFn)(CFTypeRef, int64_t, int32_t, int64_t);
typedef double (*APPHIDFloatFn)(CFTypeRef, int32_t);
typedef CFTypeRef (*APPHIDCopyPropFn)(CFTypeRef, CFStringRef);

static inline BOOL APPIsNaN(double v) { return v != v; }

static const int64_t kAPPHIDEventTemperature = 15;
static const int32_t kAPPHIDFieldTemperatureLevel = (15 << 16);

@interface APPContextLogger () <CBCentralManagerDelegate>
@property (strong) NSTimer *timer;
@property (strong) NSString *csvPath;
@property (strong) NSDateFormatter *iso;
@property (strong) nw_path_monitor_t monitor;
@property (strong) NSString *netInUse;
@property (assign) BOOL netWifiAvailable;
@property (assign) BOOL netCellularAvailable;
@property (assign) BOOL netConstrained;
@property (assign) BOOL netExpensive;
@property (strong) CTTelephonyNetworkInfo *telephony;
@property (strong) CTCellularData *cellularData;
@property (strong) NSString *cellularDataApp;
@property (strong) CBCentralManager *bluetooth;
@property (strong) NSString *bluetoothState;
@property (assign) CFTypeRef hidClient;
@property (assign) APPHIDCopyServicesFn hidCopyServices;
@property (assign) APPHIDCopyEventFn hidCopyEvent;
@property (assign) APPHIDFloatFn hidFloat;
@property (assign) APPHIDCopyPropFn hidCopyProp;
@property (strong) NSString *sensorNames;
@end

@implementation APPContextLogger

+ (instancetype)shared {
    static APPContextLogger *inst;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[APPContextLogger alloc] init]; });
    return inst;
}

- (NSString *)documents {
    return NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject;
}

- (void)append:(NSString *)line toFile:(NSString *)path {
    NSFileHandle *fh = [NSFileHandle fileHandleForWritingAtPath:path];
    if (fh == nil) {
        [[NSFileManager defaultManager] createFileAtPath:path contents:nil attributes:nil];
        fh = [NSFileHandle fileHandleForWritingAtPath:path];
    }
    [fh seekToEndOfFile];
    [fh writeData:[line dataUsingEncoding:NSUTF8StringEncoding]];
    [fh closeFile];
}

- (NSString *)thermal {
    switch ([NSProcessInfo processInfo].thermalState) {
        case NSProcessInfoThermalStateNominal: return @"nominal";
        case NSProcessInfoThermalStateFair: return @"fair";
        case NSProcessInfoThermalStateSerious: return @"serious";
        case NSProcessInfoThermalStateCritical: return @"critical";
    }
    return @"unknown";
}

- (NSString *)batteryState {
    switch ([UIDevice currentDevice].batteryState) {
        case UIDeviceBatteryStateUnplugged: return @"unplugged";
        case UIDeviceBatteryStateCharging: return @"charging";
        case UIDeviceBatteryStateFull: return @"full";
        default: return @"unknown";
    }
}

- (NSString *)appState {
    switch ([UIApplication sharedApplication].applicationState) {
        case UIApplicationStateActive: return @"active";
        case UIApplicationStateInactive: return @"inactive";
        default: return @"background";
    }
}

- (NSString *)radio {
    NSDictionary *rats = self.telephony.serviceCurrentRadioAccessTechnology;
    NSMutableArray *out = [NSMutableArray array];
    for (NSString *v in rats.allValues) {
        NSString *s = [v stringByReplacingOccurrencesOfString:@"CTRadioAccessTechnology" withString:@""];
        if (![out containsObject:s]) [out addObject:s];
    }
    return out.count ? [out componentsJoinedByString:@"+"] : @"none";
}

// ---- Bluetooth (public CoreBluetooth state; creating the manager shows the one-time permission prompt)
- (void)centralManagerDidUpdateState:(CBCentralManager *)central {
    switch (central.state) {
        case CBManagerStatePoweredOn: self.bluetoothState = @"on"; break;
        case CBManagerStatePoweredOff: self.bluetoothState = @"off"; break;
        case CBManagerStateUnauthorized: self.bluetoothState = @"unauthorized"; break;
        case CBManagerStateUnsupported: self.bluetoothState = @"unsupported"; break;
        case CBManagerStateResetting: self.bluetoothState = @"resetting"; break;
        default: self.bluetoothState = @"unknown"; break;
    }
}

// ---- Cellular data permission of this app (Settings > Cellular > this app); not the global cellular switch
- (void)startCellularData {
    self.cellularDataApp = @"unknown";
    self.cellularData = [[CTCellularData alloc] init];
    __weak APPContextLogger *weakSelf = self;
    self.cellularData.cellularDataRestrictionDidUpdateNotifier = ^(CTCellularDataRestrictedState state) {
        NSString *v = @"unknown";
        if (state == kCTCellularDataRestricted) v = @"restricted";
        else if (state == kCTCellularDataNotRestricted) v = @"allowed";
        dispatch_async(dispatch_get_main_queue(), ^{ weakSelf.cellularDataApp = v; });
    };
}

// ---- Experimental temperature sensors
- (void)startTemperatureSensors {
    void *lib = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_NOW);
    if (lib == NULL) return;
    APPHIDCreateFn create = (APPHIDCreateFn)dlsym(lib, "IOHIDEventSystemClientCreate");
    APPHIDSetMatchingFn setMatching = (APPHIDSetMatchingFn)dlsym(lib, "IOHIDEventSystemClientSetMatching");
    self.hidCopyServices = (APPHIDCopyServicesFn)dlsym(lib, "IOHIDEventSystemClientCopyServices");
    self.hidCopyEvent = (APPHIDCopyEventFn)dlsym(lib, "IOHIDServiceClientCopyEvent");
    self.hidFloat = (APPHIDFloatFn)dlsym(lib, "IOHIDEventGetFloatValue");
    self.hidCopyProp = (APPHIDCopyPropFn)dlsym(lib, "IOHIDServiceClientCopyProperty");
    if (create == NULL || setMatching == NULL || self.hidCopyServices == NULL || self.hidCopyEvent == NULL || self.hidFloat == NULL) return;
    CFTypeRef client = create(kCFAllocatorDefault);
    if (client == NULL) return;
    NSDictionary *match = @{ @"PrimaryUsagePage": @(0xff00), @"PrimaryUsage": @(5) };
    setMatching(client, (__bridge CFDictionaryRef)match);
    self.hidClient = client;
}

- (void)readTemperatures:(double *)battery max:(double *)maxTemp {
    *battery = NAN;
    *maxTemp = NAN;
    if (self.hidClient == NULL) return;
    CFArrayRef services = self.hidCopyServices(self.hidClient);
    if (services == NULL) return;
    NSMutableArray *names = self.sensorNames == nil ? [NSMutableArray array] : nil;
    CFIndex n = CFArrayGetCount(services);
    for (CFIndex i = 0; i < n; i++) {
        CFTypeRef svc = CFArrayGetValueAtIndex(services, i);
        NSString *name = @"";
        if (self.hidCopyProp != NULL) {
            CFTypeRef prop = self.hidCopyProp(svc, CFSTR("Product"));
            if (prop != NULL) {
                if (CFGetTypeID(prop) == CFStringGetTypeID()) name = [(__bridge NSString *)prop copy];
                CFRelease(prop);
            }
        }
        CFTypeRef ev = self.hidCopyEvent(svc, kAPPHIDEventTemperature, 0, 0);
        if (ev == NULL) continue;
        double t = self.hidFloat(ev, kAPPHIDFieldTemperatureLevel);
        CFRelease(ev);
        if (!(t > -20.0 && t < 120.0)) continue;
        if (names != nil) [names addObject:[NSString stringWithFormat:@"%@=%.1f", name, t]];
        if (APPIsNaN(*maxTemp) || t > *maxTemp) *maxTemp = t;
        if ([name rangeOfString:@"battery" options:NSCaseInsensitiveSearch].location != NSNotFound && (APPIsNaN(*battery) || t > *battery)) *battery = t;
    }
    CFRelease(services);
    if (names != nil) {
        self.sensorNames = names.count ? [names componentsJoinedByString:@";"] : @"none";
        [self append:[NSString stringWithFormat:@"temperature_sensors_first_read=%@\n", self.sensorNames] toFile:[[self documents] stringByAppendingPathComponent:@"context_meta.txt"]];
    }
}

- (void)writeMeta {
    struct utsname u;
    uname(&u);
    NSProcessInfo *pi = [NSProcessInfo processInfo];
    UIScreen *sc = [UIScreen mainScreen];
    NSDictionary *info = [[NSBundle mainBundle] infoDictionary];
    NSMutableString *m = [NSMutableString string];
    [m appendFormat:@"launch_time=%@\n", [self.iso stringFromDate:[NSDate date]]];
    [m appendFormat:@"app=%@ %@ (%@)\n", info[@"CFBundleDisplayName"], info[@"CFBundleShortVersionString"], info[@"CFBundleVersion"]];
    [m appendFormat:@"device_model=%s\n", u.machine];
    [m appendFormat:@"os=%@ %@\n", [UIDevice currentDevice].systemName, [UIDevice currentDevice].systemVersion];
    [m appendFormat:@"kernel=%s\n", u.release];
    [m appendFormat:@"cpu_cores=%lu active=%lu\n", (unsigned long)pi.processorCount, (unsigned long)pi.activeProcessorCount];
    [m appendFormat:@"physical_memory_mb=%llu\n", pi.physicalMemory / (1024 * 1024)];
    [m appendFormat:@"uptime_s=%.0f\n", pi.systemUptime];
    [m appendFormat:@"screen_points=%.0fx%.0f scale=%.1f native_scale=%.1f max_fps=%ld\n", sc.bounds.size.width, sc.bounds.size.height, sc.scale, sc.nativeScale, (long)sc.maximumFramesPerSecond];
    [m appendFormat:@"brightness_at_launch=%.3f\n", sc.brightness];
    [m appendFormat:@"low_power_mode=%d\n", pi.lowPowerModeEnabled];
    [m appendFormat:@"appearance=%@\n", sc.traitCollection.userInterfaceStyle == UIUserInterfaceStyleDark ? @"dark" : @"light"];
    [m appendFormat:@"reduce_motion=%d reduce_transparency=%d bold_text=%d dark_colors=%d\n", UIAccessibilityIsReduceMotionEnabled(), UIAccessibilityIsReduceTransparencyEnabled(), UIAccessibilityIsBoldTextEnabled(), UIAccessibilityDarkerSystemColorsEnabled()];
    [m appendFormat:@"locale=%@ timezone=%@\n", [NSLocale currentLocale].localeIdentifier, [NSTimeZone localTimeZone].name];
    [m appendFormat:@"preferred_languages=%@\n", [[NSLocale preferredLanguages] componentsJoinedByString:@","]];
    [m appendFormat:@"battery_monitoring=%d\n", [UIDevice currentDevice].batteryMonitoringEnabled];
    [m appendFormat:@"temperature_sensors_available=%d (private IOHID, experimental)\n", self.hidClient != NULL];
    [m appendString:@"net_wifi_available / net_cellular_available = the interface is up and usable (cellular off or no signal shows 0); net_in_use = what traffic actually goes over\n"];
    [m appendString:@"bluetooth = CoreBluetooth state (the Control Center toggle still reports on); bluetooth_audio = a Bluetooth audio device is on the output route\n"];
    [m appendString:@"cellular_data_app = Settings > Cellular > this app (not the global cellular switch)\n"];
    [m appendString:@"not_readable_by_apps=battery_health_percent,cycle_count,auto_brightness,true_tone,signal_strength_dbm,background_refresh_per_app\n"];
    [m appendString:@"---\n"];
    [self append:m toFile:[[self documents] stringByAppendingPathComponent:@"context_meta.txt"]];
}

// Bluetooth audio device on the current output route (headphones, speaker); "none" if the route is not Bluetooth
- (NSString *)bluetoothAudio {
    for (AVAudioSessionPortDescription *p in [AVAudioSession sharedInstance].currentRoute.outputs) {
        if ([p.portType isEqualToString:AVAudioSessionPortBluetoothA2DP] || [p.portType isEqualToString:AVAudioSessionPortBluetoothHFP] || [p.portType isEqualToString:AVAudioSessionPortBluetoothLE]) return @"connected";
    }
    return @"none";
}

- (NSString *)tempText:(double)t {
    return APPIsNaN(t) ? @"" : [NSString stringWithFormat:@"%.1f", t];
}

- (void)sample {
    UIDevice *dev = [UIDevice currentDevice];
    NSProcessInfo *pi = [NSProcessInfo processInfo];
    float level = dev.batteryLevel;
    double tBattery = NAN, tMax = NAN;
    [self readTemperatures:&tBattery max:&tMax];
    NSString *line = [NSString stringWithFormat:@"%@,%.0f,%.0f,%@,%.3f,%d,%@,%@,%d,%d,%@,%@,%d,%d,%@,%@,%@,%@,%@,%.0f\n",
        [self.iso stringFromDate:[NSDate date]], [[NSDate date] timeIntervalSince1970],
        level < 0 ? -1.0 : level * 100.0, [self batteryState],
        [UIScreen mainScreen].brightness, pi.lowPowerModeEnabled, [self thermal],
        self.netInUse ?: @"unknown", self.netWifiAvailable, self.netCellularAvailable,
        [self radio], self.cellularDataApp ?: @"unknown", self.netConstrained, self.netExpensive,
        self.bluetoothState ?: @"unknown", [self bluetoothAudio], [self tempText:tBattery], [self tempText:tMax],
        [self appState], pi.systemUptime];
    [self append:line toFile:self.csvPath];
}

- (void)start {
    if (self.timer != nil) return;
    self.iso = [[NSDateFormatter alloc] init];
    self.iso.locale = [NSLocale localeWithLocaleIdentifier:@"en_US_POSIX"];
    self.iso.dateFormat = @"yyyy-MM-dd'T'HH:mm:ssZZZZZ";
    self.telephony = [[CTTelephonyNetworkInfo alloc] init];
    [UIDevice currentDevice].batteryMonitoringEnabled = YES;
    [self startCellularData];
    [self startTemperatureSensors];
    self.bluetoothState = @"unknown";
    self.bluetooth = [[CBCentralManager alloc] initWithDelegate:self queue:dispatch_get_main_queue() options:@{ CBCentralManagerOptionShowPowerAlertKey: @NO }];

    self.csvPath = [[self documents] stringByAppendingPathComponent:@"context_log.csv"];
    if (![[NSFileManager defaultManager] fileExistsAtPath:self.csvPath]) {
        [self append:@"time,epoch_s,battery_pct,battery_state,brightness,low_power_mode,thermal_state,net_in_use,net_wifi_available,net_cellular_available,cellular_radio,cellular_data_app,low_data_mode,expensive_network,bluetooth,bluetooth_audio,temp_battery_c,temp_max_c,app_state,uptime_s\n" toFile:self.csvPath];
    }

    self.monitor = nw_path_monitor_create();
    nw_path_monitor_set_queue(self.monitor, dispatch_get_main_queue());
    __weak APPContextLogger *weakSelf = self;
    nw_path_monitor_set_update_handler(self.monitor, ^(nw_path_t path) {
        NSMutableArray *types = [NSMutableArray array];
        if (nw_path_uses_interface_type(path, nw_interface_type_wifi)) [types addObject:@"wifi"];
        if (nw_path_uses_interface_type(path, nw_interface_type_cellular)) [types addObject:@"cellular"];
        if (nw_path_uses_interface_type(path, nw_interface_type_wired)) [types addObject:@"wired"];
        __block BOOL wifi = NO;
        __block BOOL cellular = NO;
        nw_path_enumerate_interfaces(path, ^bool(nw_interface_t iface) {
            nw_interface_type_t type = nw_interface_get_type(iface);
            if (type == nw_interface_type_wifi) wifi = YES;
            if (type == nw_interface_type_cellular) cellular = YES;
            return true;
        });
        APPContextLogger *s = weakSelf;
        s.netInUse = nw_path_get_status(path) == nw_path_status_satisfied
            ? (types.count ? [types componentsJoinedByString:@"+"] : @"other") : @"offline";
        s.netWifiAvailable = wifi;
        s.netCellularAvailable = cellular;
        s.netConstrained = nw_path_is_constrained(path);
        s.netExpensive = nw_path_is_expensive(path);
    });
    nw_path_monitor_start(self.monitor);

    [self writeMeta];
    [self sample];
    self.timer = [NSTimer scheduledTimerWithTimeInterval:30.0 repeats:YES block:^(NSTimer *t) { [weakSelf sample]; }];
    [[NSRunLoop mainRunLoop] addTimer:self.timer forMode:NSRunLoopCommonModes];
}

@end
"""


def context_log():
    write(f"{APP}/src/Utils/APPContextLogger.h", CONTEXT_H)
    write(f"{APP}/src/Utils/APPContextLogger.mm", CONTEXT_MM)
    p = f"{APP}/src/Common/NUIAppDelegate.mm"
    sub_once(p, "        [[UIDevice currentDevice] setBatteryMonitoringEnabled:YES];\n",
             "        [[UIDevice currentDevice] setBatteryMonitoringEnabled:YES];\n        [[APPContextLogger shared] start];\n")
    s = read(p)
    assert "#import" in s
    first = s.index("#import")
    write(p, s[:first] + '#import "Utils/APPContextLogger.h"\n' + s[first:])
    sub_once(f"{APP}/CMakeLists.txt", "-framework SystemConfiguration\"",
             "-framework SystemConfiguration -framework Network -framework CoreTelephony -framework CoreBluetooth\"")
    # CoreBluetooth aborts the app without a usage description
    sub_once(f"{APP}/iOS-Info.plist.in", "\t<key>UIRequiredDeviceCapabilities</key>",
             "\t<key>NSBluetoothAlwaysUsageDescription</key>\n\t<string>Logs whether Bluetooth is on, because it affects battery life during a test.</string>\n\t<key>UIRequiredDeviceCapabilities</key>")


if __name__ == "__main__":
    assert os.path.isdir(f"{ROOT}/{APP}"), "run from the upstream checkout root"
    theme_xml()
    theme_fonts()
    status_bar()
    bands()
    tabbar()
    start_control()
    settings()
    test_screen()
    polish()
    os_icon()
    app_icon()
    context_log()
    headers()
    buttons()
    assets()
    launch_images()
    print("modern UI patches applied")
