<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="design/readme/banner-dark.png">
    <img src="design/readme/banner-light.png" alt="KTools. Robot parts for Autodesk Fusion, without the busywork. A gearbox with a lightened plate, a belt drive, herringbone gears and standoffs." width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/DarrenChan99/KTools/releases/latest"><img src="https://img.shields.io/github/v/release/DarrenChan99/KTools?label=release&color=1a62a0" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Autodesk%20Fusion-add--in-2b8ee0" alt="Autodesk Fusion add-in">
  <img src="https://img.shields.io/badge/Windows%20%7C%20macOS-4d5965" alt="Windows and macOS">
  <img src="https://img.shields.io/badge/FTC-23346%20Kalipso-6b3fb5" alt="FTC team 23346 Kalipso">
</p>

<p align="center">
  <a href="https://github.com/DarrenChan99/KTools/releases/latest"><b>Download</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#tools">Tools</a> ·
  <a href="design/GUIDE.md">Guide</a> ·
  <a href="design/SETTINGS.md">Settings</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

KTools adds thirteen buttons to Autodesk Fusion for the parts robotics teams draw over and over: pulleys, belts, gears,
lightened plates, screw holes and standoffs. It also has a searchable library of goBILDA parts, checks a design for mistakes,
rounds corners, and prepares plates for a CNC router or laser cutter. Type the numbers, check the preview, press OK. It is made by
FTC team 23346, Kalipso, around goBILDA and REV hardware.

> [!NOTE]
> Many recent changes are tested outside Fusion but have not been run inside it yet; the [changelog](CHANGELOG.md) says
> which. Try it in a copy of your design first, and [tell us](https://github.com/DarrenChan99/KTools/issues) if something looks wrong.

## Tools

<table>
<tr>
<td width="50%" valign="top">
<img src="resources/pulley/toolclip@2x.png" alt="Pulley" width="100%">
<h3><img src="resources/pulley/32x32@2x.png" alt="" width="28" height="28" align="top"> Pulley</h3>
<p>HTD 3 mm and 5 mm timing pulleys, or two and their belt from a centre distance and a ratio, with filleted teeth, flanges, a round or hex bore and goBILDA hub holes.</p>
</td>
<td width="50%" valign="top">
<img src="resources/belt/toolclip@2x.png" alt="Belt" width="100%">
<h3><img src="resources/belt/32x32@2x.png" alt="" width="28" height="28" align="top"> Belt</h3>
<p>Belts around two or three pulleys and up to two idlers. Type a stock belt length and KTools finds the spacing. HTD, GT2 and XL.</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="resources/gear/toolclip@2x.png" alt="Herringbone Gear" width="100%">
<h3><img src="resources/gear/32x32@2x.png" alt="" width="28" height="28" align="top"> Herringbone Gear</h3>
<p>A whole herringbone gear in one step, or a pair in mesh from a centre distance and a ratio.</p>
</td>
<td width="50%" valign="top">
<img src="resources/lighten/toolclip@2x.png" alt="Lighten" width="100%">
<h3><img src="resources/lighten/32x32@2x.png" alt="" width="28" height="28" align="top"> Lighten</h3>
<p>Pockets a flat part around its holes, with rib and border sizes set for your material and thickness. <b>Delighten</b> in the same window makes any pocketed plate solid again.</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="resources/hole/toolclip@2x.png" alt="Smart Hole" width="100%">
<h3><img src="resources/hole/32x32@2x.png" alt="" width="28" height="28" align="top"> Smart Hole</h3>
<p>Pick the screw and the fit: clearance, tap, heat-set insert, counterbore, countersink or bearing. Sizes suit 3D printing, CNC or laser, and KTools remembers yours.</p>
</td>
<td width="50%" valign="top">
<img src="resources/standoff/toolclip@2x.png" alt="Standoff" width="100%">
<h3><img src="resources/standoff/32x32@2x.png" alt="" width="28" height="28" align="top"> Standoff</h3>
<p>Click holes on a plate. KTools measures the gap, picks the goBILDA standoff or square beam that fits, and joints it in place.</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="resources/ccdist/toolclip@2x.png" alt="Centre Distance" width="100%">
<h3><img src="resources/ccdist/32x32@2x.png" alt="" width="28" height="28" align="top"> Centre Distance</h3>
<p>Draws the exact spacing for a belt, #25 chain or gear pair as a sketch line you can edit later or build a belt on.</p>
</td>
<td width="50%" valign="top">
<img src="resources/bolt/toolclip@2x.png" alt="Bolt Pattern" width="100%">
<h3><img src="resources/bolt/32x32@2x.png" alt="" width="28" height="28" align="top"> Bolt Pattern</h3>
<p>Hole patterns for goBILDA, REV, servos and bearings, or your own circle, square or grid.</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="resources/review/toolclip@2x.png" alt="Design Review" width="100%">
<h3><img src="resources/review/32x32@2x.png" alt="" width="28" height="28" align="top"> Design Review</h3>
<p>Finds the silly mistakes before you make parts: overlaps, thin spots, wrong holes, holes that do not line up and loose parts. Click one to zoom to it.</p>
</td>
<td width="50%" valign="top">
<img src="resources/laser/toolclip@2x.png" alt="Laser Sheet" width="100%">
<h3><img src="resources/laser/32x32@2x.png" alt="" width="28" height="28" align="top"> Laser Sheet</h3>
<p>Packs flat parts onto a piece of wood around what is already cut out, and saves one DXF for LightBurn.</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="resources/smooth/toolclip@2x.png" alt="Smooth" width="100%">
<h3><img src="resources/smooth/32x32@2x.png" alt="" width="28" height="28" align="top"> Smooth</h3>
<p>Rounds the corners of plates and 3D prints in one go. Each corner gets a size that suits its strength and weight, and holes, bores and gear teeth stay as they are.</p>
</td>
<td width="50%" valign="top">
<img src="resources/cnc/toolclip@2x.png" alt="CNC Plate" width="100%">
<h3><img src="resources/cnc/32x32@2x.png" alt="" width="28" height="28" align="top"> CNC Plate</h3>
<p>Arranges aluminum plates on a sheet, makes the toolpaths in Fusion and saves one checked Mach3 file per bit. Made for our OMIO X8 router and its bits. Simulate and air cut first.</p>
</td>
</tr>
<tr>
<td colspan="2" valign="top">
<img src="design/readme/parts-library.webp" alt="A goBILDA motor, U-channel, hub and beam in color, beside the Parts Library panel with a search for 312 rpm motor" width="100%">
<h3><img src="resources/parts/32x32@2x.png" alt="" width="28" height="28" align="top"> Parts Library</h3>
<p>Search 1,635 goBILDA parts in a panel beside your design and double-click to add one, named and colored. The parts and sizes you use most come first, and you can star any part or size. A part downloads from goBILDA the first time you add it, so that needs internet.</p>
</td>
</tr>
</table>

### Add pockets, or take them away

Click the side of a plate and Lighten pockets it. Set **Action** to **Delighten** and the plate is solid again, with its screw,
bearing and shaft holes still open. That also works on plates KTools did not make. These are real results from the add-in's own code:

<img src="design/readme/lighten-results.png" alt="A plate, the same plate with pockets, and filled again; a tube with only the clicked wall pocketed; an imported plate with pockets, before and after Delighten" width="100%">

### Lighten patterns

Lighten puts the best pattern for your part's shape at the top of the list. These were drawn by the add-in's own code,
each at the lightest strength setting.

<table>
<tr>
<td align="center" width="33%"><img src="design/readme/pattern-bearing-anchors.svg" alt="Bearing anchors pattern" width="100%"><br>Bearing anchors</td>
<td align="center" width="33%"><img src="design/readme/pattern-staggered.svg" alt="Staggered pattern" width="100%"><br>Staggered</td>
<td align="center" width="33%"><img src="design/readme/pattern-truss.svg" alt="Truss pattern" width="100%"><br>Truss</td>
</tr>
<tr>
<td align="center" width="33%"><img src="design/readme/pattern-voronoi.svg" alt="Voronoi pattern" width="100%"><br>Voronoi</td>
<td align="center" width="33%"><img src="design/readme/pattern-honeycomb.svg" alt="Honeycomb pattern" width="100%"><br>Honeycomb</td>
<td align="center" width="33%"><img src="design/readme/pattern-gear-spokes.svg" alt="Gear spokes pattern" width="100%"><br>Gear spokes</td>
</tr>
</table>

## Install

You need [Autodesk Fusion](https://www.autodesk.com/products/fusion-360) on Windows or macOS. Nothing else to install.

1. **Download.** Open the [latest release](https://github.com/DarrenChan99/KTools/releases/latest) and, under **Assets**, click
   **`KTools-x.y.z.zip`**. Don't use "Source code".
2. **Unzip it.** Move the **`KTools`** folder inside to a place where it can stay, such as Documents. Fusion loads
   KTools from there every time, so don't leave it in Downloads.
3. **Open the add-ins window.** In Fusion, go to **Utilities > Add-Ins > Scripts and Add-Ins**, or press
   <kbd>Shift</kbd> + <kbd>S</kbd>.
4. **Add KTools.** Click **+**, choose **Script or add-in from device** if Fusion asks, and pick the `KTools` folder
   (the one with `KTools.py` directly inside).
5. **Run it.** Select KTools in the list and turn on **Run**. Turn on **Run on Startup** to load it every time.

You should now see a **KTools** panel on the **Solid** tab. Centre Distance and Bolt Pattern are also under
**Create > KTools** when you edit a sketch.

<details>
<summary><b>Update to a new version</b></summary>

1. In **Scripts and Add-Ins**, stop KTools.
2. If you edited `config/materials.json` or `config/hardware.json`, keep a copy.
3. Replace the old `KTools` folder with the new one, in the same place.
4. Run KTools again.

Hole sizes you saved in Smart Hole, and your Parts Library favorites and downloaded parts, are kept in your user folder, so
updating does not touch them.

</details>

<details>
<summary><b>Uninstall</b></summary>

Stop KTools in **Scripts and Add-Ins**, remove it from the list, then delete the `KTools` folder. Parts you made stay in
your designs.

</details>

<details>
<summary><b>It doesn't show up, or something fails</b></summary>

| Problem | Try this |
| --- | --- |
| Fusion won't accept the folder | Pick the folder that has `KTools.py` directly inside, not the folder around it. |
| No KTools panel | Check that you are in the Design workspace on the Solid tab, and that KTools is running in Scripts and Add-Ins. |
| It vanished after a restart | Turn on **Run on Startup**, and check that the folder has not moved. |
| Buttons appear twice, or act like an old version | Two copies are installed. Stop both and remove the old one. |
| A tool shows an error | [Open an issue](https://github.com/DarrenChan99/KTools/issues) with a screenshot and `KTools.log`, from the `KTools` folder in your home folder. The log can contain file paths, so read it before you post it. |

</details>

## Make your first part

<img src="design/readme/dialog-pulley.png" alt="The Pulley dialog" width="300" align="right">

1. On the **Solid** tab, open **KTools > Pulley**.
2. Set the **teeth**, and a **tooth width** about 1 mm wider than your belt.
3. Pick the bore: round, or hex to fit your shaft.
4. Press **Update preview** to see it. The line at the bottom shows the finished diameters.
5. Press **OK**.

Most other tools preview by themselves when you change a setting. Pulley and Herringbone Gear take longer to rebuild, so they
wait for the button. **Auto preview** turns this on or off in any dialog. Previews are simplified, and OK builds the full part.

Hover over any setting to see what it does and a good starting value. The [settings page](design/SETTINGS.md) has the same
text with diagrams.

<br clear="right">

## Before you cut or print

- Hole sizes are starting points. Print a small test piece and change the sizes to suit your machine.
- Lighten and Smooth size ribs and corners with rules of thumb. They do not calculate loads or stress.
- Some hole patterns have not been checked against the real part. They are marked `check` in
  [`config/hardware.json`](config/hardware.json).

You can edit materials, screw sizes and stock lengths in the [`config`](config) folder.

## Contributing

Bug reports and ideas are welcome in [issues](https://github.com/DarrenChan99/KTools/issues). The geometry in `core/` is plain Python, so you can work on it
and test it without Fusion:

```sh
git clone https://github.com/DarrenChan99/KTools.git
cd KTools
python3 -m pip install pytest pillow
python3 -m pytest -q tests          # geometry
python3 tools/check_dialogs.py      # every dialog, with a stand-in for Fusion
```

| Folder | What's in it |
| --- | --- |
| `core/` | Geometry, no Fusion code |
| `commands/` | The dialogs and the Fusion side |
| `config/` | Materials, screws, hole patterns and stock lengths |
| `resources/` | Icons and hover pictures |
| `design/` | Guide, specs and the [handoff](design/HANDOFF.md). Read that before changing code. |

---

<p align="center">
  <img src="resources/kalipso.webp" alt="Kalipso 23346 logo" width="88"><br>
  Made by FTC team 23346, Kalipso.<br>
  <sub>Not affiliated with Autodesk, goBILDA, REV Robotics or <i>FIRST</i>.</sub>
</p>
