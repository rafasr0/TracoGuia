# Drawing with Traço Guia

[English home](../README.md) · [Português (Brasil)](../README.pt-BR.md) · [Download v0.16.0](https://github.com/rafasr0/TracoGuia/raw/refs/heads/main/dist/TracoGuia-0.16.0.zip)

This guide pairs English instructions with the **Portuguese labels** you’ll see in Traço Guia. For a first sketch, start with [installation and a hands-and-knees pose](../README.md#install).

[Controls](#editor-controls) · [Feet and hands](#feet-and-hands) · [Characters and poses](#characters-and-poses) · [Groups](#group-scenes) · [Drawing guides](#drawing-guides) · [Troubleshooting](#troubleshooting) · [Development](#development)

## Editor controls

Open **Guias** (Guides) in the Traço Guia panel. **Novo estudo** creates a new 1800 × 2520 px canvas with paper, a locked guide and a drawing layer. **Usar tela** adds a guide and a transparent drawing layer to the current canvas. Use an 8-bit RGB/Alpha document at least 64 pixels wide and tall, up to 16 million pixels.

Choose **Editar pose 3D** (Edit 3D pose) or **Editar cena 3D** (Edit 3D scene). The three tabs are **Pose**, **Corpo** (Body) and **Cena** (Scene).

| Action | Pen, mouse or keyboard |
| --- | --- |
| Pose the figure | Drag a dot. The selected point turns orange. Pick a hidden point by name under **Articulação** (Joint). |
| Change the view | Drag the background or use **Escolher vista** (Choose view). Pick **Frente** (front), **Três quartos** (three-quarter), **Perfil** (side), **Costas** (back), **De cima** (high) or **De baixo** (low). |
| Nudge a point | Use the arrow keys with the editor canvas focused. Hold **Shift** for a larger step. |
| Move a point forward or back | Open **Pose → Ajustes da pose → Profundidade** (Depth). Positive values move the point toward the front of the body. Check from the side. |
| Lock or release a joint | Right-click the dot, use a pen button mapped to right-click, or press **F** with the editor canvas focused. A purple square marks a locked point. |
| Undo or redo | **Ctrl+Z** or **Ctrl+Shift+Z** while the editor is open. |
| Hide the controls | Clear **Cena → Câmera e exibição → Mostrar pontos** (Show points). The points never appear on the guide layer. |
| Use full screen | Press **F11** to toggle full screen. **Esc** returns to the window. |

**Aplicar pose** (Apply pose) or **Aplicar cena** (Apply scene) updates the guide. **Cancelar** discards the current editor changes. The editor’s undo history ends when it closes. Save the drawing as a **.kra** file to keep the pose, camera and joint locks editable.

### Choosing a movement mode

Use **Pose → Movimento** (Movement).

- **Articulado** (Articulated) keeps limb lengths fixed while you exaggerate a gesture. Use **Inverter dobra** (Flip bend) to change the bend of an elbow or knee.
- **Realista** (Realistic) adds approximate joint limits. A blue ring marks the joint that stopped moving. If an old pose has a reversed knee or elbow, select it and try **Ajustes da pose → Corrigir dobra** (Correct bend).
- **Livre (deformar)** (Free deform) lets you stretch and separate segments. Switching back to Articulado keeps the current lengths. **Ajustes da pose → Reparar pose** (Repair pose) reconnects the figure using its proportions and returns to Articulado.

### Moving a hand without moving the elbow

Right-click the elbow to lock it. In **Articulado**, drag the wrist to swing the forearm in an arc. Drag the hand tip to rotate just the palm. Right-click the elbow again to release it. **Pose → Apoios → Soltar pontos fixos** clears all joint locks on the selected figure.

A locked point stays in place relative to the figure as you pose it. Moving or turning the whole figure takes its locks with it. Use the separate hand and foot supports below to keep a limb planted while moving the torso.

## Feet and hands

Under **Pose → Apoios** (Supports), **Fixar pés** (Pin feet) and **Fixar mãos** (Pin hands) work independently for each side. **Esq.** means left and **Dir.** means right. These labels follow the front view and stay the same as the camera turns. Each figure has its own supports.

Pinning keeps a foot where it already is when you move the hips, even if it is in the air. **Pés no chão** (Feet on ground) brings the feet to the floor. A right-click lock also prevents a direct drag on the locked point.

### Kick

1. Choose **Pose inicial → Em pé** (Standing) and set **Movimento** to **Realista**.
2. Under **Apoios → Fixar pés**, leave only **Esq.** checked. A green ring marks the supporting ankle. If it is above the floor, choose **Apoiar pé esquerdo** (Plant left foot).
3. Choose **Escolher vista → Perfil**. Drag the right **ankle** up and forward. Use the toe point to change the direction of the foot.
4. Move the pelvis. The supporting knee bends and the free leg follows the hips. To swap sides, use **Ajustes da pose → Espelhar pose** (Mirror pose).

![A kick with the left foot planted and the right leg lifted.](../dist/Chute-0.13.png)

### Kneeling

For a quick start, choose **Pose inicial → De joelhos** (Kneeling). The preset uses the current body proportions and keeps the scene camera. Drag the waist to lean forward.

To make the transition by hand, start standing in **Realista**. Keep both feet pinned and use the side view. Drag the pelvis down and toward the face until the knees touch the grid. Click **Pés no chão** to fold the feet back. To stand up, lift the pelvis. When the editor flags a tucked foot, use **Pés no chão** again and continue lifting.

![Side view of the mannequin resting on both knees with the tops of the feet on the floor.](../dist/Joelhos-0.15.png)

### Hands and knees

Choose **Pose inicial → Quatro apoios**. The editor selects the chest. Pull the orange point down to bend the elbows.

To build the pose from kneeling, lean the chest or waist forward in side view. Pull each wrist toward the grid. Pin the palms under **Apoios → Fixar mãos** or choose **Mãos no chão** (Hands on ground). This places and pins the checked hands, or both hands if neither is checked. Release one hand to shift the weight.

For a table pose, choose **Apoiar na mesa** (Place hands on table) and lower the chest. The elbows bend within reach. **Mostrar mesa** toggles the table in the editor. For the drawing layer, use **Traços-guia → Mesa de apoio**.

![Both palms and knees resting on the perspective grid in Realista mode.](../dist/Quatro-apoios-0.16.png)

## Characters and poses

Save a **character** to reuse a specific build and outfit. Save a **pose** to put the same gesture on different characters. Both libraries live on your computer and save immediately, even if you later cancel a scene edit.

### Shape a character

Select the figure and open **Corpo → Tipo de corpo** (Body type). Choose a neutral, masculine or feminine base. **Altura** scales height from 25% to 200%. **Gordura** (Body fat) and **Musculatura** (Muscle) change the silhouette from −100 to +100 relative to that base.

**Corpo → Proporções** lets you adjust 15 measurements. Move a slider or enter a percentage. Changes apply to both sides of the selected body.

| Region | Measurements |
| --- | --- |
| **Cabeça e tronco** | Head size, neck and torso length, shoulder, chest, waist and hip width |
| **Braços e mãos** | Upper arm and forearm length, arm width, hand size |
| **Pernas e pés** | Thigh and shin length, leg width, foot size |

Try duplicating a character, then set **Cabeça** (head) to 140%, **Ombros** (shoulders) to 85% and **Tronco** (torso) to 90%. Orbit the pair to compare silhouettes. If a slider stops early, release the affected hand or foot support and try again.

**Vincular comprimentos** links the lengths of the two arm or leg segments for the next adjustment. **Restaurar proporções** resets all 15 measurements to 100% while keeping the current height and body type.

### Save a character

1. Open **Corpo → Meus manequins** (My mannequins). Enter a name and choose **Salvar cópia** (Save copy).
2. In another drawing, open the same library and select the character. The preview starts standing. Check **Usar pose salva** (Use saved pose) to restore the saved gesture.
3. Choose **Adicionar à cena** (Add to scene) for an independent copy or **Substituir atual** (Replace current) to keep the selected figure’s position and rotation. The new copy starts without the previous scene’s table or point locks.

### Transfer a pose

1. Select the source figure. Open **Pose → Minhas poses** (My poses), name the gesture and choose **Salvar pose** (Save pose).
2. Select the target character. Open **Minhas poses** and preview the gesture from the front, side, back, three-quarter view or current scene camera. If **Ajustar braços** (Adjust arms) appears, toggle it to compare the fit.
3. Choose **Aplicar pose**. The character keeps its name, clothes, proportions, placement and facing direction. Check the hands and feet, confirm the editor changes and save the drawing as a **.kra** file.

![The same waving pose on three figures with different proportions.](../dist/Poses-0.12.png)

A transferred pose uses the target’s limb lengths. Shorter arms may land in a different place. Applying a pose releases hand supports and removes that figure’s table. A conflicting point lock can prevent the transfer.

To back up the libraries, copy `tracoguia/manequins` and `tracoguia/poses` from Krita’s data folder. Hover over the message below the name field to see the path. Deleting a library entry leaves the copies in existing drawings intact.

## Group scenes

For a group, try a wide canvas and choose **Guias → Usar tela**. Open **Editar pose 3D** and choose **+ Adicionar** (Add). All figures now share a camera.

1. Tap a body or select its name. Only the selected figure shows its joint controls. With the points visible, drag the torso between the dots to slide that figure along the floor.
2. Use **Cena → Posição na cena** (Scene placement) for **Lado** (sideways), **Distância** (depth), **Elevação** (height) and **Girar corpo** (turn). This section also has **Duplicar** (Duplicate) and **Remover** (Remove).
3. Choose **De cima** to space the group out. Put a seated figure in front and move the standing figures farther back. Switch to **De baixo** to see the group from a low angle. Drag the background to fine-tune the view.
4. Choose **Aplicar cena**. To change a different figure’s clothing or guides, reopen **Editar cena 3D**, select that figure and apply. The guide opacity and perspective grid affect the whole group.

![A seated figure in the foreground and three standing figures in the same perspective, before and after applying the guide.](pose-to-guide.png)

The camera turns through 360° and tilts from −85° to +85°. The editor adjusts the framing to fit the group. Changing the angle updates the guide while your paint stays in place. Settle on a view before you ink.

## Drawing guides

Use the **Guias** panel to choose how much help you want. Lower **Opacidade** (Opacity) to fade the lines. Sketch on **Meu traço** (My drawing) and toggle **Ocultar guia** (Hide guide) to check the silhouette.

| Option | What appears on the guide layer |
| --- | --- |
| **Corpo inteiro** | Full figure outlines |
| **Estrutura simples** | A simple skeleton for gesture drawing |
| **Só roupa** | Clothing outlines for the selected outfit |
| **Partes escolhidas** | Just the parts you select under **Traços-guia**, including individual arms and legs |

**Roupa** (Clothing) includes a tank top, T-shirt, long sleeves, jacket, swimsuit, dress, shorts, pants and two skirt lengths. The outlines follow the body. Folds and fabric movement are yours to draw.

**Mostrar chão** displays a translucent grid and contact shadows in the editor. To include the grid in the guide, enable **Traços-guia → Chão em perspectiva** (Perspective floor). The grid is off by default on the canvas.

**Guardar pose em camada** or **Guardar cena em camada** stores a flat copy of the current view in the **Guias da cena** group. Use **Ctrl+T** to transform that copy. It stays fixed when the camera moves. Hide the guide and any saved guide copies before exporting your artwork.

In **Referências** (References), open local images and sample colors. In **Pincel** (Brush), compare **Básica** (Basic) and **Estabilizador** (Stabilizer) with your pen. Smoothing affects Krita’s freehand brush and may carry over to other documents.

## Troubleshooting

- **A joint stops moving.** A blue ring indicates a joint limit. An orange contact ring marks a collision. Check the hint above **Desfazer** (Undo). Release conflicting point locks or hand and foot supports if needed.
- **A foot looks twisted.** In **Realista**, move the leg by the ankle. Rotate the toes using the tip. Check the side view and use **Pés no chão** to bring a foot back above the floor. **Ajustes da pose → Limitar tornozelos** tightens ankle limits while moving the leg or pelvis. Direct toe rotation stays limited in Realista either way.
- **The arms will not cross.** Move one wrist forward with **Profundidade**, bring it across the chest, then move the other arm a little higher or lower. Check from the side. **Ajustes da pose → Evitar colisões** (Avoid collisions) can be switched off for intentional overlaps.
- **Two surfaces overlap.** Collision checks use approximate head, torso and limb shapes in Articulado and Realista. They skip clothes and the table. Extreme proportions, transferred poses and joints can still overlap. The editor has 21 control points and no individual finger controls.
- **The guide stopped updating.** The plugin protects manual changes to the guide pixels. Rename the edited guide layer, then choose **Usar tela** for a fresh one. Keep your artwork on **Meu traço** or another paint layer.

## Development

From the repository root, use Python 3.12 to run the unit tests and build the plugin. The build writes `dist/TracoGuia-0.16.0.zip`.

```sh
python -B -m unittest discover -s tests
python build.py
python -B tests/import_zip.py "<Krita installation directory>"
```

For the Windows integration tests, create a dedicated `local` directory in the project root. Set `TRACOGUIA_TEST` to the absolute path of that root. Place `tests/tracoguia_prova.py` in `%APPDATA%\kritarunner\pykrita`. From that folder, with Krita’s executables on your PATH, run `kritarunner.com -s tracoguia_prova -f run`. Check `local/runner.log` in the project for the results. The tests use KritaRunner’s profile and write their output under `local`.

After the integration run, use `python -B tests/starter.py --3d` in the repository root to prepare an editable four-figure scene. Other examples include `--apoios` (hands and knees), `--joelhos` (kneeling), `--chute` (kick), `--poses` (one pose on three bodies) and `--mesa` (table support). The script leaves existing examples in place. Drawings and local reference files stay out of the repository.
