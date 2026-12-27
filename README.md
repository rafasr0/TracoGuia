# Traço Guia · 3D Character Poser for Krita

**English** · [Português (Brasil)](README.pt-BR.md)

Pose one character or a whole scene in 3D. Find your camera angle, turn the view into a drawing guide, and sketch by hand on a separate layer in Krita.

**[Download ZIP · v0.18.0](https://github.com/rafasr0/TracoGuia/raw/refs/heads/main/dist/TracoGuia-0.18.0.zip)** · [Install](#install) · [Artist’s guide](docs/guide.md)

![Four posed figures in the 3D editor on the left and the same scene as a line guide in Krita on the right.](docs/pose-to-guide.png)

Traço Guia works offline and starts in English. Switch to Brazilian Portuguese under **Guides → ⋯ → Português (Brasil)**. The setting takes effect immediately and stays in your Krita profile. Tested on Windows with Krita 5.3.5 and PyQt5.

## Install

1. Download **TracoGuia-0.18.0.zip** using the link above. Keep it zipped. GitHub’s **Code → Download ZIP** contains the entire project and won’t work in the plugin importer.
2. In Krita, choose **Tools → Scripts → Import Python Plugin from File…** and select the plugin ZIP. Enable Traço Guia when prompted and restart Krita.
3. Open a document, then choose **Settings → Dockers → Traço Guia**. You can also use **Tools → Scripts → Traço Guia — Open panel**.

If the panel is missing, open **Settings → Configure Krita → Python Plugin Manager**, enable **Traço Guia** and restart Krita. [Krita’s plugin installation guide](https://docs.krita.org/en/user_manual/python_scripting/install_custom_python_plugin.html) also covers manual installation.

## Try your first pose

1. In **Guides**, choose **New study** and then **Edit 3D pose**. To work over an open drawing, choose **Use canvas** instead of **New study**.
2. In the top bar, change **Articulated** to **Realistic**, then choose **Starting pose → Hands and knees**.
3. Drag the orange chest point down with the left mouse button. Watch the elbows bend while the hands stay planted. Drag the background to orbit the camera. Right-click a point to lock or release it.
4. Choose **Apply pose**. Sketch on **My drawing** and click the eye beside **Opacity** to hide the guide.

![The compact editor with a figure on hands and knees. Pose, movement and view selectors sit above the mannequin.](docs/editor.png)

**Tools** opens the **Pose**, **Body** and **Scene** tabs. Use them to plant feet, adjust proportions or add another character. Click **Tools** again to get the full drawing area back.

Save as **.kra** to keep the scene editable. Changing the camera updates the guide. Your brush strokes stay where you drew them.

## Check the pose from four angles

Press **Q** with the editor canvas focused, or click the four squares beside full screen. Drag a joint in **Front**, **Side** or **Top** and watch it move in **Camera**. Only the camera view goes onto the guide layer. [Quad view controls](docs/guide.md#quad-view)

![One kick seen from the scene camera, front, side and above, with the same ankle selected in all four views.](docs/quad.png)

## Keep a pose for later

Open **Starting pose → My poses**. **Save pose** creates a thumbnail of the editor pose automatically. Click a thumbnail to see the gesture on your current character, compare another angle, then double-click to apply it. The **Examples** tab has six poses to try. [How pose transfer works](docs/guide.md#transfer-a-pose)

![The pose gallery shows a kick from two angles above a row of six thumbnails.](docs/gallery.png)

## What would you like to draw?

| Try this | How to start |
| --- | --- |
| [A kick or a kneeling pose](docs/guide.md#feet-and-hands) | Plant one foot, move the other ankle, or lower the hips with both feet planted. |
| [A recurring character](docs/guide.md#characters-and-poses) | Save the character’s proportions and try different poses from your library. |
| [Several characters in perspective](docs/guide.md#group-scenes) | Add figures, position each one, then orbit a shared camera. |
| [A costume or a loose gesture](docs/guide.md#drawing-guides) | Show just the clothing, a simple skeleton or the body parts you need. |

[Mouse and keyboard controls](docs/guide.md#editor-controls) · [Troubleshooting](docs/guide.md#troubleshooting) · [Build and test](docs/guide.md#development)
