![version](https://img.shields.io/badge/version-16%2B-8331AE)
![platform](https://img.shields.io/static/v1?label=platform&message=mac-intel%20|%20mac-arm&color=blue)
[![license](https://img.shields.io/github/license/miyako/4d-plugin-dock-tile)](LICENSE)
![downloads](https://img.shields.io/github/downloads/miyako/4d-plugin-dock-tile/total)

# 4d-plugin-dock-tile

Control the Dock tile of the running 4D application on macOS: set or read the badge label, bounce the icon, replace or read the application icon, draw a progress indicator over the icon, and read the Dock tile size and the usable screen area. The plugin drives AppKit's `NSDockTile` and `NSApplication` APIs. Results are `Text`, `Longint`, `Real` and `Picture` values.

Download builds from [Releases](https://github.com/miyako/4d-plugin-dock-tile/releases).

## Release workflows

The two release workflows are independent and manual. **Bump version** takes one
required `patch`, `minor`, or `major` choice (default `patch`) and commits only
source version tokens to the selected branch. It never builds, tags, releases,
or starts Build. The selected event SHA must still be the branch's exact remote
head, including in the actual push advertisement. Its executable committed
pre-push guard is mandatory; branch movement or guard replacement fails closed.

**Build** has no custom inputs: use GitHub's built-in ref selector. It reads the
canonical version from that immutable selected SHA, checks that neither a tag
nor any draft/published release occupies it, and repeats the check after native
build, signing, notarization and stapling. Publication is serialized across refs,
not promised FIFO. Build creates a new `vX.Y.Z` tag at the selected SHA, a new
public release with empty notes, and only `Dock.Tile-X.Y.Z.zip` and
`Dock.Tile-X.Y.Z.dmg` (GitHub converts the local filenames' spaces to dots).
An explicit nonempty `GH_TOKEN`, supplied by the workflow, is required.

Version authority remains `MARKETING_VERSION`, coordinated with the three
project-level `CURRENT_PROJECT_VERSION` fields and the copied source
`English.lproj/InfoPlist.strings`. The original Bump header promised this
coordination, but its implementation updated only marketing fields. The
migration aligns stale source build/localization tokens to the existing
**2.4.0**, without incrementing it. Source plist references and the absent build
key, original encodings/line endings, and committed prebuilt destination metadata
are preserved. **`v2.4.0` is already published; run Bump version separately before
the first new Build.** Existing tags/releases are never reused or overwritten.

Native behavior remains macOS-only: Default configuration, deployment target
11.5, arm64 and x86_64 required, executable i386 rejected, and the original
runtime-dylib architecture checks retained. The committed Windows64 stub and
QuickLook resource ship unchanged; there is no Windows build. The Deployment-only
custom signing phase remains unchanged and is inactive in Default. Only exact
generated leaves/intermediates are cleaned; packaged siblings and resources are
not recursively deleted. Final checks retain fresh outputs, verify built metadata
and exact copied resources, and require every packaged generated leaf (including
the executable and signature) to be a nonempty regular nonsymlink file.

API, authentication, malformed responses, races, native, notary, staple or output
validation failures stop publication. A failed create/upload can leave a tag,
release or assets behind: inspect the reported retained IDs and exact selected
SHA manually. There is no automatic retry, rollback, deletion, update or clobber.
Do not rerun an occupied version expecting it to repair a partial release; resolve
that state explicitly or make a separate source bump and Build. The offline
regressions use real local Git/bare remotes and closed-PATH native/credential/API
doubles, not real Apple services or 4D:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
actionlint
```

| Command | Returns | Purpose |
|---|---|---|
| [DOCK SET BADGE](#dock-set-badge) | — | Set or clear the badge label on the Dock icon |
| [DOCK Get badge](#dock-get-badge) | `Text` | Read the current badge label |
| [DOCK Bounce](#dock-bounce) | `Longint` (always `0`, see caveat) | Request user attention (bounce the Dock icon) |
| [DOCK CANCEL BOUNCE](#dock-cancel-bounce) | — | Cancel an attention request |
| [DOCK SET ICON](#dock-set-icon) | — | Replace the application icon in the Dock |
| [DOCK Get icon](#dock-get-icon) | `Picture` | Read the current application icon (TIFF) |
| [DOCK SET PROGRESS](#dock-set-progress) | — | Draw a progress bar, circle or squircle over the Dock icon |
| [DOCK GET SIZE](#dock-get-size) | — | Read the Dock tile size |
| [DOCK GET SCREEN FRAME](#dock-get-screen-frame) | — | Read the visible frame of the main screen (without menu bar and Dock) |
| [DOCK SET MENU](#dock-set-menu) | — | Add items to the Dock icon's application menu |

**Platforms:** macOS only (Intel and Apple Silicon). 4D v16 or later.

---

## Requirements & platform notes

- **macOS only.** The plugin bundle contains a `Windows64` binary, but it is the generic Plugin Wizard stub: none of the commands is implemented on Windows.
- **macOS 11.5 or later** for builds from this repository (the Xcode project's deployment target).
- **For 4D v17 and earlier**, move `manifest.json` from `Contents/Resources` to `Contents`.
- **Badges can be disabled by the user.** Badge display depends on the notification settings for the 4D application in System Settings. [DOCK SET BADGE](#dock-set-badge) succeeds silently even when the badge is not shown.

<img width="668" alt="badge" src="https://user-images.githubusercontent.com/1725068/92133614-8b915b00-ee43-11ea-96e3-ab222be0fb72.png">

- **The badge is removed when the plugin is unloaded** (when 4D quits).
- **Main-process execution.** [DOCK SET BADGE](#dock-set-badge), [DOCK Get badge](#dock-get-badge), [DOCK Bounce](#dock-bounce), [DOCK CANCEL BOUNCE](#dock-cancel-bounce), [DOCK SET ICON](#dock-set-icon), [DOCK Get icon](#dock-get-icon), [DOCK GET SIZE](#dock-get-size) and [DOCK GET SCREEN FRAME](#dock-get-screen-frame) run their work in 4D's main process and return when it is done. [DOCK SET PROGRESS](#dock-set-progress) and [DOCK SET MENU](#dock-set-menu) schedule their work on the main thread and return immediately.
- **Thread safety.** `manifest.json` declares every command thread-safe. Calling the main-process commands above from a preemptive process has not been verified.
- **Value ownership.** The JSON helpers in `4DPlugin-JSON.cpp` release every value that `PA_GetObjectProperty` returns, but only when the call succeeded. `ob_get_o` and `ob_get_c` hand their reference to the caller, who must release it. `tests/ownership/run.sh` checks this with a synthetic 4D engine and ASan/UBSan, without touching the Dock.
- **No 4D errors.** No command raises a 4D error. Failures are silent: an empty result, or nothing happens.
- **Attention constants.** The plugin defines the constant theme *Dock Bounce Option*:

| Constant | Value |
|---|---|
| `Dock_Bounce_One_Second` | 10 |
| `Dock_Bounce_Indefinite` | 1 |

---

## DOCK SET BADGE

### Syntax

```
DOCK SET BADGE ( label )
```

| Parameter | Type | Description |
|---|---|---|
| `label` | Text | Badge text. Pass `""` to remove the badge |

### Description

Sets the badge label shown on the 4D application's Dock icon and redraws the tile. An empty `label` removes the badge. Any text is accepted; the Dock shows it in a red bubble, usually a number.

### Example

From the plugin's own test method (`TEST.4dm`):

```4d
DOCK SET BADGE ("111")
```

Remove the badge:

```4d
DOCK SET BADGE ("")
```

---

## DOCK Get badge

### Syntax

```
DOCK Get badge → label
```

| Parameter | Type | Description |
|---|---|---|
| Result | Text | The current badge label, or `""` if there is no badge |

### Description

Returns the badge label currently set on the Dock tile, by [DOCK SET BADGE](#dock-set-badge) or by any other code in the 4D process.

### Example

```4d
$label:=DOCK Get badge
If ($label="")
	DOCK SET BADGE ("1")
End if 
```

---

## DOCK Bounce

### Syntax

```
DOCK Bounce ( type ) → result
```

| Parameter | Type | Description |
|---|---|---|
| `type` | Longint | Attention request type. On return, holds the request identifier (see below) |
| Result | Longint | Always `0` (see below) |

### Description

Calls `-[NSApplication requestUserAttention:]` to bounce the 4D icon in the Dock. AppKit only makes the request when 4D is **not** the active application. When 4D is active, nothing happens and the identifier is `0`.

AppKit has two request types: `0` (critical: bounce until the application becomes active) and `10` (informational: bounce once). `Dock_Bounce_One_Second` (10) is the informational request. `Dock_Bounce_Indefinite` is defined as `1`, which is **not** one of AppKit's values, and how AppKit treats `1` has not been verified. For the critical, bounce-until-active behaviour, pass `0`.

**The function result is always `0`.** The plugin writes the request identifier back into the `type` parameter, not into the result. To get the identifier for [DOCK CANCEL BOUNCE](#dock-cancel-bounce), pass a variable and read it after the call (second example).

### Example

From the plugin's own test method (`TEST.4dm`). Because the result is always `0`, `$id` is `0` here and the cancel has no effect:

```4d
  //only when the app is not active
$id:=DOCK Bounce (Dock_Bounce_Indefinite)
DOCK CANCEL BOUNCE ($id)
```

To get a usable identifier, pass a variable:

```4d
C_LONGINT($request)
$request:=Dock_Bounce_One_Second
DOCK Bounce ($request)
  // $request now holds the request identifier (0 if 4D was active)
DOCK CANCEL BOUNCE ($request)
```

---

## DOCK CANCEL BOUNCE

### Syntax

```
DOCK CANCEL BOUNCE ( request )
```

| Parameter | Type | Description |
|---|---|---|
| `request` | Longint | Request identifier, as written back by [DOCK Bounce](#dock-bounce) |

### Description

Calls `-[NSApplication cancelUserAttentionRequest:]` with `request`. A critical request also stops by itself when 4D becomes active, so this command is mostly useful to stop bouncing while 4D is still in the background.

### Example

See [DOCK Bounce](#dock-bounce).

---

## DOCK SET ICON

### Syntax

```
DOCK SET ICON ( icon )
```

| Parameter | Type | Description |
|---|---|---|
| `icon` | Picture | New application icon |

### Description

Converts `icon` to a native image and sets it as the application icon image (`-[NSApplication setApplicationIconImage:]`). This changes the icon of the running 4D process only: the application file is not modified, and the icon reverts when 4D quits. If the picture cannot be converted (for example an empty picture), nothing happens.

### Example

```4d
C_PICTURE($icon)
$icon:=DOCK Get icon
  // ... modify $icon with 4D picture commands ...
DOCK SET ICON ($icon)
```

---

## DOCK Get icon

### Syntax

```
DOCK Get icon → icon
```

| Parameter | Type | Description |
|---|---|---|
| Result | Picture | The current application icon, as a TIFF picture |

### Description

Returns the current application icon image (`-[NSApplication applicationIconImage]`), encoded as TIFF at the image's nominal size. If the icon cannot be rendered or encoded, the result is an empty picture. (The failure checks were added in 2.4.0; earlier builds did not check.)

### Example

```4d
C_PICTURE($icon)
$icon:=DOCK Get icon
If (Picture size($icon)>0)
	  // use $icon
End if 
```

---

## DOCK SET PROGRESS

### Syntax

```
DOCK SET PROGRESS ( progress {; options} )
```

| Parameter | Type | Description |
|---|---|---|
| `progress` | Real | Progress between `0` and `1`. `0` or less, or `1` or more, shows the plain icon |
| `options` | Object | Optional drawing options (see below) |

`options` properties:

| Property | Type | Description |
|---|---|---|
| `style` | Real | `0` = bar (default), `1` = circle, `2` = squircle (rounded square following the icon outline) |
| `lineWidth` | Real | Stroke width, or bar height, in points. Defaults: bar `10`, circle `4`, squircle `5` |
| `radius` | Real | Circle style only: radius in points. Default `30` |
| `inset` | Real | Squircle style only: extra inset in points, added to the built-in inset of `14.4` |
| `color` | Object | `red`, `green`, `blue` and optional `alpha` (default `1`), each between `0` and `1`. Default: white |

### Description

Draws a progress indicator over the application icon in the Dock. On the first call, the plugin installs an image view as the Dock tile's content view. Each call then redraws that view from the current application icon, with the indicator on top. The command returns immediately; the drawing happens on the main thread.

- When `progress` is `0` or less, or `1` or more, the plain application icon is shown. Use this to clear the indicator.
- Values in `options` must be numbers. A missing or non-numeric property uses its default. In `color`, a missing `red`, `green` or `blue` component is `0`.
- A `style` other than `0`, `1` or `2` draws the icon with no indicator.
- The Dock tile keeps the plugin's image view after the indicator is cleared, showing a snapshot of the application icon taken at the last call. (Inferred: a later [DOCK SET ICON](#dock-set-icon) may not show in the Dock until the next [DOCK SET PROGRESS](#dock-set-progress) call.)
- Builds up to release 2.3.0 do not include this command. In builds made with the macOS 14 SDK or later before 2.4.0, the circle and squircle styles could crash 4D on macOS 11 to 13.

### Example

From the plugin's test database (form `プログレス`, form method, `On Timer` branch). It cycles through the styles and colours:

```4d
	: (Form event code:C388=On Timer:K2:25)
		
		Form:C1466.progress:=Form:C1466.progress+0.01
		If (Form:C1466.progress>1)  // loop 0 to 1
			Form:C1466.progress:=Form:C1466.progress-1
			Form:C1466.options.style:=Form:C1466.options.style+1
			If (Form:C1466.options.style>2)  // loop style from 0 to 2
				Form:C1466.options.style:=0
				Form:C1466.colorIndex:=Form:C1466.colorIndex+1
				If (Form:C1466.colorIndex>=Form:C1466.colors.length)
					Form:C1466.colorIndex:=0
				End if 
				Form:C1466.options.color:=Form:C1466.colors[Form:C1466.colorIndex]
			End if 
		End if 
		
		DOCK SET PROGRESS(Form:C1466.progress; Form:C1466.options)
```

From the same form method, clearing the indicator with a single parameter (`progress` is `0` here):

```4d
			DOCK SET PROGRESS(Form:C1466.progress)
```

A red circle at 40%:

```4d
$options:=New object("style"; 1; "radius"; 40; "lineWidth"; 6; \
	"color"; New object("red"; 1; "green"; 0.2; "blue"; 0.2))
DOCK SET PROGRESS(0.4; $options)
```

---

## DOCK GET SIZE

### Syntax

```
DOCK GET SIZE ( width ; height )
```

| Parameter | Type | Description |
|---|---|---|
| `width` | Real | Receives the Dock tile width in points |
| `height` | Real | Receives the Dock tile height in points |

### Description

Returns the size of the application's Dock tile (`-[NSDockTile size]`).

### Example

```4d
C_REAL($width;$height)
DOCK GET SIZE ($width;$height)
```

---

## DOCK GET SCREEN FRAME

### Syntax

```
DOCK GET SCREEN FRAME ( x ; y ; width ; height )
```

| Parameter | Type | Description |
|---|---|---|
| `x` | Real | Receives the left edge of the visible frame |
| `y` | Real | Receives the bottom edge of the visible frame |
| `width` | Real | Receives the width of the visible frame |
| `height` | Real | Receives the height of the visible frame |

### Description

Returns the visible frame of the main screen (`[[NSScreen mainScreen] visibleFrame]`): the screen area minus the menu bar and the Dock. Values are in points, in macOS screen coordinates: the origin is the **bottom-left** corner of the primary screen and `y` grows upward, whereas 4D window coordinates start at the top-left. "Main screen" is the screen that contains the key window, which is not necessarily the primary screen. If no screen is available, all four values are `0`.

### Example

From the previous version of this README. It resizes the frontmost window so that it reaches the Dock:

```4d
DOCK GET SCREEN FRAME ($x;$y;$width;$height)

$offsetY:=102  //Design Mode Tool Bar

SET WINDOW RECT($x;$offsetY;$x+$width;$height+Menu bar height;Frontmost window)
```

---

## DOCK SET MENU

### Syntax

```
DOCK SET MENU ( options )
```

| Parameter | Type | Description |
|---|---|---|
| `options` | Object | Menu definition. Pass `New object()` to remove every custom item |

`options.items` is a collection of objects:

| Property | Type | Description |
|---|---|---|
| `title` | Text | Label of the item in the menu |
| `methodName` | Text | Project method to run when the item is chosen |

### Description

Adds items to the menu that macOS shows when the Dock icon is right-clicked (or clicked and held). Each call replaces the previous menu. The command returns immediately: the items are installed on the main thread.

Choosing an item runs the project method named by `methodName` in a new 4D process named `$dockmenu`, outside the process that built the menu, so the method runs as ordinary 4D code. Items whose `title` or `methodName` is missing or empty are ignored.

The menu is exposed through the application delegate's `applicationDockMenu:` method, which is added to the delegate class the first time the command is called. Passing an object without items (or `New object()`) empties the menu, so the Dock falls back to the standard system menu.

### Example

```4d
DOCK SET MENU(New object("items"; New collection( \
	New object("title"; "Test Method"; "methodName"; "TEST"); \
	New object("title"; "Refresh manifest"; "methodName"; "update_manifest_json"))))

// remove the custom items
DOCK SET MENU(New object())
```

### Limitations

- Submenus are not implemented: nested `items` in an item object are ignored.
- The menu belongs to the application, not to a window or a process.

---

## Error handling & troubleshooting

- **The badge does not appear.** Check the notification settings for 4D in System Settings: badges can be turned off per application.
- **The icon does not bounce.** AppKit only bounces when 4D is not the active application, so [DOCK Bounce](#dock-bounce) does nothing while 4D is frontmost.
- **[DOCK Bounce](#dock-bounce) returns 0.** The result is always `0`. Pass a variable as the parameter and read the request identifier from it after the call.
- **`Dock_Bounce_Indefinite` behaves unexpectedly.** Its value is `1`, not AppKit's critical request value `0`. Pass `0` for a bounce-until-active request.
- **[DOCK Get icon](#dock-get-icon) returns an empty picture.** The icon could not be rendered or encoded as TIFF. Check with `Picture size`.
- **The progress indicator stays visible.** Call [DOCK SET PROGRESS](#dock-set-progress) with `0` (or `1`) to show the plain icon again.
- **The Dock menu does not appear.** The custom items are only shown once [DOCK SET MENU](#dock-set-menu) has received at least one valid item, and the Dock menu itself must be requested while 4D is running.
- **[DOCK SET PROGRESS](#dock-set-progress) ignores an option.** Option values must be numbers. A text value such as `"40"` is ignored and the default applies.
- **The screen frame looks upside down.** [DOCK GET SCREEN FRAME](#dock-get-screen-frame) uses bottom-left-origin macOS coordinates, not 4D's top-left window coordinates.
- **Nothing happens on Windows.** The Windows binary is a stub; the commands are macOS only.

---

## Quick reference

```4d
DOCK SET BADGE ("3")
$label:=DOCK Get badge
DOCK SET BADGE ("")

$request:=Dock_Bounce_One_Second
DOCK Bounce ($request)  // $request = request identifier
DOCK CANCEL BOUNCE ($request)

$icon:=DOCK Get icon
DOCK SET ICON ($icon)

DOCK SET PROGRESS(0.5; New object("style"; 0))
DOCK SET PROGRESS(0)

DOCK SET MENU(New object("items"; New collection( \
	New object("title"; "Test Method"; "methodName"; "TEST"))))
DOCK SET MENU(New object())

DOCK GET SIZE ($width;$height)
DOCK GET SCREEN FRAME ($x;$y;$width;$height)
```
