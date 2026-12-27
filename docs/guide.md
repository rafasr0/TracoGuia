# Drawing with Traço Guia

[English home](../README.md) · [Português (Brasil)](../README.pt-BR.md) · [Download v0.18.0](https://github.com/rafasr0/TracoGuia/raw/refs/heads/main/dist/TracoGuia-0.18.0.zip)

The plugin starts in English. To change languages, open **Guides → ⋯** and choose **Português (Brasil)**. To switch back, select **Guias → ⋯ → English**. [See the language menu](language.png). Your files, custom names and saved poses stay unchanged. For a first sketch, start with [installation and a hands-and-knees pose](../README.md#install).

[Controls](#editor-controls) · [Feet and hands](#feet-and-hands) · [Characters and poses](#characters-and-poses) · [Groups](#group-scenes) · [Drawing guides](#drawing-guides) · [Troubleshooting](#troubleshooting) · [Development](#development)

## Editor controls

Open **Guides** in the Traço Guia panel. **New study** creates a new 1800 × 2520 px canvas with paper, a locked guide and a drawing layer. **Use canvas** adds a guide and a transparent drawing layer to the current canvas. If a full-body guide is already present, **New study** is in **⋯**. Use an 8-bit RGB/Alpha document at least 64 pixels wide and tall, up to 16 million pixels.

Choose **Edit 3D pose** or **Edit 3D scene**. Use the top bar for starting poses, movement and camera views. **Tools** opens the **Pose**, **Body** and **Scene** tabs. Click **Tools** again to close the sidebar. The selected joint and its lock stay in the bottom bar.

![The editor with the optional Tools sidebar open.](tools.png)

| Action | Mouse or keyboard |
| --- | --- |
| Pose the figure | Left-drag a dot. The selected point turns orange. Pick a hidden point by name in the bottom-left selector. |
| Change the view | Drag the background or use **Choose view**. Pick **Front**, **Three-quarter**, **Side**, **Back**, **From above** (high) or **From below** (low). |
| Edit from four angles | Click the four squares beside full screen, or press **Q** with the canvas focused. Repeat to return to one view. |
| Nudge a point | Use the arrow keys with the editor canvas focused. Hold **Shift** for a larger step. |
| Move a point forward or back | Open **Tools → Pose → Pose settings → Depth**. Positive values move the point toward the front of the body. Check from the side. |
| Lock or release a joint | Right-click the dot, click the padlock, or press **F** with the editor canvas focused. A purple square marks a locked point. |
| Undo or redo | **Ctrl+Z** or **Ctrl+Shift+Z** while the editor is open. |
| Hide the controls | Clear **Tools → Scene → Camera and display → Show points**. The points never appear on the guide layer. |
| Use full screen | Press **F11** to toggle full screen. **Esc** returns to the window. |

**Apply pose** or **Apply scene** updates the guide. **Cancel** discards the current editor changes. The editor’s undo history ends when it closes. Save the drawing as a **.kra** file to keep the pose, camera and joint locks editable.

### Quad view

To pose a kick, select the ankle in **Front** and drag it up. In **Side**, drag the same point horizontally to change how far the leg reaches. Use **Top** to check the direction of the foot. All four views edit the same scene. If two dots overlap, choose the joint by name in the bottom bar before dragging.

![The same ankle selected in all four views.](quad.png)

- **Camera** shows the perspective used for the drawing guide. Drag its background to orbit. The other three views stay fixed and use parallel projection.
- **Front**, **Side** and **Top** let you move along the two visible axes. In a group, drag a body between the dots to position the whole figure. While you drag, the editor simplifies the surfaces and keeps the active figure in front. After release it restores full detail one view at a time.
- Scroll over any pane to zoom toward the cursor. Middle-drag to pan. You can also left-drag the background of a fixed view. Double-click empty space to fit that view again. These framing controls affect the editor only.

### Choosing a movement mode

Use the movement selector in the top bar, initially labeled **Articulated**.

- **Articulated** keeps limb lengths fixed while you exaggerate a gesture. Use **Flip bend** to change the bend of an elbow or knee.
- **Realistic** adds approximate joint limits. A blue ring marks the joint that stopped moving. If an old pose has a reversed knee or elbow, select it and try **Pose settings → Correct bend**.
- **Free deform** lets you stretch and separate segments. Switching back to Articulated keeps the current lengths. **Pose settings → Repair pose** reconnects the figure using its proportions and returns to Articulated.

### Moving a hand without moving the elbow

Right-click the elbow to lock it. In **Articulated**, drag the wrist to swing the forearm in an arc. Drag the hand tip to rotate just the palm. Right-click the elbow again to release it. **Tools → Pose → Supports → Unlock all points** clears all joint locks on the selected figure.

A locked point stays in place relative to the figure as you pose it. Moving or turning the whole figure takes its locks with it. Use the separate hand and foot supports below to keep a limb planted while moving the torso.

## Feet and hands

Under **Tools → Pose → Supports**, **Pin feet** and **Pin hands** work independently for each side. Side labels follow the front view and stay the same as the camera turns. Each figure has its own supports.

Pinning keeps a foot where it already is when you move the hips, even if it is in the air. **Feet on ground** brings the feet to the floor. A right-click lock also prevents a direct drag on the locked point.

### Kick

1. Choose **Starting pose → Standing** and switch the movement selector to **Realistic**.
2. Under **Tools → Pose → Supports → Pin feet**, leave only **Left** checked. A green ring marks the supporting ankle. If it is above the floor, choose **Plant left foot**.
3. Set **Choose view** to **Side**. Drag the right **ankle** up and forward. Use the toe point to change the direction of the foot.
4. Move the pelvis. The supporting knee bends and the free leg follows the hips. To swap sides, use **Pose settings → Mirror pose**.

![A kick with the left foot planted and the right leg lifted.](kick.png)

### Kneeling

For a quick start, choose **Starting pose → Kneeling**. The preset uses the current body proportions and keeps the scene camera. Drag the waist to lean forward.

To make the transition by hand, start standing in **Realistic**. Keep both feet pinned and use the side view. Drag the pelvis down and toward the face until the knees touch the grid. Click **Feet on ground** to fold the feet back. To stand up, lift the pelvis. When the editor flags a tucked foot, use **Feet on ground** again and continue lifting.

![Side view of the mannequin resting on both knees with the tops of the feet on the floor.](kneeling.png)

### Hands and knees

Choose **Starting pose → Hands and knees**. The editor selects the chest. Pull the orange point down to bend the elbows.

To build the pose from kneeling, lean the chest or waist forward in side view. Pull each wrist toward the grid. Pin the palms under **Supports → Pin hands** or choose **Hands on ground**. This places and pins the checked hands, or both hands if neither is checked. Release one hand to shift the weight.

For a table pose, choose **Tools → Pose → Supports → Hands on table** and lower the chest. The elbows bend within reach. **Show table** toggles the table in the editor. For the drawing layer, use **Selected parts → Guide lines → Support table**.

![Both palms and knees resting on the perspective grid in Realistic mode.](editor.png)

## Characters and poses

Save a **character** to reuse a specific build and outfit. Save a **pose** to put the same gesture on different characters. Both libraries live on your computer and save immediately, even if you later cancel a scene edit.

### Shape a character

Select the figure and open **Tools → Body → Body type**. Choose a neutral, masculine or feminine base. **Height** scales height from 25% to 200%. **Body fat** and **Muscle** change the silhouette from −100 to +100 relative to that base.

**Body → Proportions** lets you adjust 15 measurements. Move a slider or enter a percentage. Changes apply to both sides of the selected body.

| Region | Measurements |
| --- | --- |
| **Head and torso** | Head size, neck and torso length, shoulder, chest, waist and hip width |
| **Arms and hands** | Upper arm and forearm length, arm width, hand size |
| **Legs and feet** | Thigh and shin length, leg width, foot size |

Try duplicating a character, then set **Head** to 140%, **Shoulders** to 85% and **Torso** to 90%. Orbit the pair to compare silhouettes. If a slider stops early, release the affected hand or foot support and try again.

**Link lengths** links the lengths of the two arm or leg segments for the next adjustment. **Reset proportions** resets all 15 measurements to 100% while keeping the current height and body type.

### Save a character

1. Open **Tools → Body → My mannequins**. Enter a name and choose **Save copy**.
2. In another drawing, open the same library and select the character. The preview starts standing. Check **Use saved pose** to restore the saved gesture.
3. Choose **Add to scene** for an independent copy or **Replace current** to keep the selected figure’s position and rotation. The new copy starts without the previous scene’s table or point locks.

### Transfer a pose

1. Select the source figure. Open **Starting pose → My poses** or **Tools → Pose → My poses**. Enter a name and click **Save pose**. The thumbnail beside the name field shows the editor pose being saved, even while you preview a different gesture.
2. Select a target character and reopen the gallery. Click a thumbnail under **My poses** or try one of the six **Examples**. The left preview isolates the character from the scene camera. Use **Compare** on the right to check the pose from the front, side, back, three-quarter view, above or below. If **Adjust arms** appears, toggle it to compare the fit.
3. Double-click the thumbnail or choose **Apply pose**. The character keeps its name, clothes, proportions, placement and facing direction. Check the hands and feet, confirm the editor changes and save the drawing as a **.kra** file.

![The gallery compares a kick from the scene camera and the side.](gallery.png)

![The same waving pose on three figures with different proportions.](poses.png)

A transferred pose uses the target’s limb lengths. Shorter arms may land in a different place. Applying a pose releases hand supports and removes that figure’s table. A conflicting point lock can prevent the transfer.

To back up the libraries, copy `tracoguia/manequins` and `tracoguia/poses` from Krita’s data folder. Hover over the message at the bottom of the gallery to see the path. The plugin creates PNG thumbnails in `poses/miniaturas` when you save. Opening older entries rebuilds missing thumbnails from the JSON files. Deleting a library entry leaves the copies in existing drawings intact.

## Group scenes

For a group, try a wide canvas and choose **Guides → Use canvas**. Open **Edit 3D pose** and choose **Tools → + Add**. All figures now share a camera.

1. Click a body or select its name. Only the selected figure shows its joint controls. With the points visible, drag the torso between the dots to slide that figure along the floor.
2. Use **Scene → Scene placement** to move **Sideways**, change **Distance** or **Elevation**, and **Turn body**. This section also has **Duplicate** and **Remove**.
3. Choose **From above** to space the group out. Put a seated figure in front and move the standing figures farther back. Switch to **From below** to see the group from a low angle. Drag the background to fine-tune the view.
4. Choose **Apply scene**. To change a different figure’s clothing or guides, reopen **Edit 3D scene**, select that figure and apply. The guide opacity and perspective grid affect the whole group.

![A seated figure in the foreground and three standing figures in the same perspective, before and after applying the guide.](pose-to-guide.png)

The camera turns through 360° and tilts from −85° to +85°. The editor adjusts the framing to fit the group. Changing the angle updates the guide while your paint stays in place. Settle on a view before you ink.

## Drawing guides

Use the **Guides** panel to choose how much help you want. Lower **Opacity** to fade the lines. Sketch on **My drawing** and click the eye beside **Opacity** to check the silhouette.

| Option | What appears on the guide layer |
| --- | --- |
| **Full body** | Full figure outlines |
| **Simple skeleton** | A simple skeleton for gesture drawing |
| **Clothing only** | Clothing outlines for the selected outfit |
| **Selected parts** | Just the parts you select under **Selected parts → Guide lines**, including individual arms and legs |

**Clothing** includes a tank top, T-shirt, long sleeves, jacket, swimsuit, dress, shorts, pants and two skirt lengths. The outlines follow the body. Folds and fabric movement are yours to draw.

**Show floor** displays a translucent grid and contact shadows in the editor. To include the grid in the guide, enable **Selected parts → Guide lines → Perspective floor**. The grid is off by default on the canvas.

In **Guides**, open **⋯**. **Save pose to layer** or **Save scene to layer** stores a flat copy of the current view in the **Scene guides** group. Use **Ctrl+T** to transform that copy. It stays fixed when the camera moves. Hide the guide and any saved guide copies before exporting your artwork.

In **References**, open local images and sample colors. In **Brush**, compare **Basic** and **Stabilizer** with your pen. Smoothing affects Krita’s freehand brush and may carry over to other documents.

## Troubleshooting

- **A joint stops moving.** A blue ring indicates a joint limit. An orange contact ring marks a collision. Check the hint in the bottom bar. Release conflicting point locks or hand and foot supports if needed.
- **A foot looks twisted.** In **Realistic**, move the leg by the ankle. Rotate the toes using the tip. Check the side view and use **Feet on ground** to bring a foot back above the floor. **Pose settings → Limit ankles** tightens ankle limits while moving the leg or pelvis. Direct toe rotation stays limited in Realistic either way.
- **The arms will not cross.** Move one wrist forward with **Depth**, bring it across the chest, then move the other arm a little higher or lower. Check from the side. **Pose settings → Avoid collisions** can be switched off for intentional overlaps.
- **Two surfaces overlap.** Collision checks use approximate head, torso and limb shapes in Articulated and Realistic. They skip clothes and the table. Extreme proportions, transferred poses and joints can still overlap. The editor has 21 control points and no individual finger controls.
- **The guide stopped updating.** The plugin protects manual changes to the guide pixels. Rename the edited guide layer, then choose **Use canvas** for a fresh one. Keep your artwork on **My drawing** or another paint layer.

## Development

From the repository root, use Python 3.12 to run the unit tests and build the plugin. The build writes `dist/TracoGuia-0.18.0.zip`.

```sh
python -B -m unittest discover -s tests
python build.py
python -B tests/import_zip.py "<Krita installation directory>"
```

For the Windows integration tests, create a dedicated `local` directory in the project root. Set `TRACOGUIA_TEST` to the absolute path of that root. Place `tests/tracoguia_prova.py` in `%APPDATA%\kritarunner\pykrita`. From that folder, with Krita’s executables on your PATH, run `kritarunner.com -s tracoguia_prova -f run`. Check `local/runner.log` in the project for the results. The tests use KritaRunner’s profile and write their output under `local`.

Set `TRACOGUIA_BENCHMARK=1` before starting KritaRunner to include optional performance measurements. The `PERF` lines report simulated wrist drags in Realistic mode in a 960 × 714 window. Each sample includes handling the mouse event and capturing the repainted editor canvas. The first movement, subsequent median, mouse release and time to restore full detail are measured separately. Display refresh and physical input latency are outside this test.

After the integration run, use `python -B tests/starter.py --3d` in the repository root to prepare an editable four-figure scene. Other examples include `--apoios` (hands and knees), `--joelhos` (kneeling), `--chute` (kick), `--poses` (one pose on three bodies) and `--mesa` (table support). The script leaves existing examples in place. Drawings and local reference files stay out of the repository.
