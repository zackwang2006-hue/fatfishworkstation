# H1R3 脸部风格候选

本批只修改真实作者模型的 Head 局部网格和脸部材质。**脸部与身材均未获用户认可，不宣称已消除恐怖谷，也不是可打印壳体。** 旧 H1R2、H2A 与本轮失败证据保留。

## 本轮待审交付

- `output/Jingjing_H1R3e_face_candidate.blend` / `.glb`：R3e 真实可编辑脸部候选，包含整个人物；只有 Head 局部与材料改变。
- `preview-R3e-final/H1R3e_face_review_comparison.png`：旧/新正面与三分之四近景，同相机、同光照；新单张900×900、24 samples。
- `evidence/R3e-final-export-audit.json`：检查65个非 Head 网格逐点等同于 H1R2；检查GLB皮肤的unlit/COLOR_0与虹膜的unlit/精细UV纹理。
- `artifact-manifest.json`：本目录文件尺寸与SHA；包含保留的失败证据，主交付文件已单列。

最终导出用 `export_R3e.py`；标注板/清单用普通Python执行 `compose_face_review.py`。R3e仍有较强平涂感、虹膜偏灰等待核对意见，用户没有给予外观认可。

## 已确认的问题与改动

原脸近景保留在 `preview-low/OLD_face_front.png`、`OLD_face_threequarter.png`。可见独立白色鼻尖亮片、鼻唇体积、眼周红棕硬线，以及强蓝青虹膜/多处亮点。原材质粗糙度已经是0.9，因此不能把问题简单归因为“玻璃材质反光”。原作者 MToon 材质在前批被转为 Principled，形成的写实明暗与动漫大眼组合，是本轮需要核对的风格问题。

实际改动包括降低鼻口局部深度、轻微圆润面颊及钝化下巴、降低局部眼表面曲率、移除三块独立鼻/下眼亮片，另两处眼亮点缩小保留。Head 从8,911顶点变为8,831顶点；删除80顶点，删除前3,324顶点坐标发生变化。XYZ最大绝对变化约0.819、4.571、1.281mm，属于整个 Head 各局部的最大值，不能误写成单一鼻尖尺寸。细节见 `evidence/face-edit-record.json`。

R3e 用精细原 UV 虹膜图案和实际 Blender 烘焙的低饱和眼图替代失败的低顶点瞳孔插值；保留眼片 alpha、蓝眼及刘海。皮肤为浅暖白绘制色、轻腮红及很轻的边缘色，鼻口几何改动仍存在。它属于明确的动漫面相方向，仍需用户核对；虹膜对比与三分之四视图的平面感可能继续需要微调。

## 失败证据

- R3：把含alpha的睫毛片误当眼白，出现白色眼圈；保留 `preview-low/R3_face_*.png` 与 `output/H1R3_face_preview.blend`。
- R3b/R3c：修正alpha并处理眼线，但可见虹膜仍沿用较强原图特征，变化不足；保留各自预览/脚本/模型。
- R3d：直接顶点插值虹膜导致模糊沙漏瞳孔，脸色灰褐且过平；**外观明确未通过**。其导出文件放在 `failed-R3d-export/`。`evidence/final-export-audit.json` 只证明当时的几何/导出技术检查，不代表视觉通过。
- R3e：待核对候选；没有把技术检查、代理视觉建议或项目人员检查等同于用户验收。

## 来源、工具与复现

来自 `../H1R2/output/Jingjing_H1R2_A2_appearance_candidate.blend`，SHA256 `19af56ace9a189f98d86e599fdbcd5fb326658928ba798bd7d0b753387b9e76a`，原文件不变。原始模型来源 https://github.com/tegnike/deepseek-chan-vrm ，commit `3aceb037df7a8b8126efea89d3a75664d1af868d`。原角色“溟月”：上善无形；女仆设计：ZipZipPipe；3D：ニケ（tegnike）；派生继续使用 **CC BY-NC-SA 4.0**，完整许可与来源记录在 `../source/`。

复用官方 Blender5.2.5 LTS，工具校验与官方无UI文档见 `../H1R2/TOOLING.md`。实际每次调用都使用 `--background --factory-startup --disable-autoexec --threads 4 --python-exit-code 1`，脚本断言后台且自动执行关闭；不启动窗口、不运行来源文件内嵌脚本。脚本顺序为 inspect_face → derive_face → refine_face_materials → refine_visible_eyes → finalize_flat_anime → refine_fine_eyes。中间输入均是前一步写入的新目录候选，源 H1R2 不被保存覆盖。

`textures/H1R3_matte_eye_atlas.png` 是 Blender 对真实模型 UV 材质烘焙的资产，不是替换三维几何的效果图。近景采用同87mm正交视场、同相机角度、同照明与曝光；局部网格、顶点绘制色和眼图变化可以独立核查。

本批不改变身体、裙、鞋或其他角色网格；必须逐点验证此范围后才能沿用相关力学几何输入。几何不变不表示身材已认可，也不表示站稳或装配通过。支架、承力路径及重心分析由独立机械批次记录。
