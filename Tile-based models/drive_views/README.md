# 驾车视角四方向视频管线（按区块参数化）

同一套代码用于 11-SW-8D 和 11-NW-19B：区块名是唯一入口参数，弯道位置、路线、地面高程和 Cesium 场景都从该区块自身的数据推导。

```powershell
python "Tile-based models/drive_views/find_curve.py"    --tile 11-NW-19B
python "Tile-based models/drive_views/build_route.py"   --tile 11-NW-19B
python "Tile-based models/drive_views/capture_views.py" --tile 11-NW-19B
python "Tile-based models/drive_views/make_report.py"   --tile 11-NW-19B
python "Tile-based models/drive_views/make_plan.py"     --tile 11-NW-19B
python "Tile-based models/drive_views/render_depth.py"  --tile 11-NW-19B
python "Tile-based models/drive_views/render_semantics.py" --tile 11-NW-19B
python "Tile-based models/drive_views/validate_semantics.py" --tile 11-NW-19B
python "Tile-based models/drive_views/instance_scene.py" --tile 11-NW-19B --rebuild
python "Tile-based models/drive_views/render_semantics.py" --tile 11-NW-19B --label-kind instance
python "Tile-based models/drive_views/validate_instances.py" --tile 11-NW-19B
python "Tile-based models/drive_views/make_grid.py" --tile 11-NW-19B
```

## 区块相关值如何得到

| 值 | 来源 |
|---|---|
| 区块边界 | `<tile>_maps/semantic.pgw` + `semantic.png` 尺寸，不写死坐标 |
| 道路中心线 | Overpass API 按区块边界外扩 220 m 查询，缓存在 `data/<tile>/osm_roads.json` |
| 弯道候选 | `find_curve.py` 按曲率筛选并按半径排序 |
| 路线 | 从选中的弯道沿相连 OSM way 自动延伸，弯心前后各取约 85 m，并裁到区块内 |
| 路面高程 | `<tile>_pointcloud/points.ply`，按路线附近点云采样；忽略 fallback/detected 点层（source 2/5），避免 11-NW-24B 这类区块的噪点把路面拉到地下 |
| 3D 场景 | `<tile>/3dtiles` + `<tile>/vendor/Cesium` |
| 输出 | `output/<tile>/` |

`find_curve.py` 默认选排名第一的弯道；要固定到某条路，可用 `build_route.py --tile ... --way-id <OSM way id>`。11-SW-8D 当初手工选定的弯道是 way `42192752`（Wyndham Street）。

## 目录

```text
drive_views/
├─ tile.py                 区块路径、边界与数据/输出目录
├─ find_curve.py           OSM 弯道候选
├─ build_route.py          路线构建 + 点云地面高程
├─ capture_views.py        四个驾驶员视角逐帧渲染
├─ capture_views.html      共享 Cesium 页面（?tile=<区块>）
├─ make_report.py          校验、弯心帧拼图、时间线
├─ make_plan.py            路线与四方向平面图
├─ render_depth.py         四个视频的相机对齐深度图/深度视频
├─ semantic_scene.py       区块级物体语义网格 + 语义/物体色板缓存
├─ render_semantics.py     四个视频的语义/实例叠加与纯色分割视频（--label-kind）
├─ validate_semantics.py   语义网格、视频帧、碎裂/空洞/边界检查
├─ instance_scene.py       Individualised 物体逐实例网格 + 点云对齐检查
├─ instance_palette.py     低饱和类别色相族 + 相邻实例色差约束调色板
├─ tb_instances.py         把 INFRASTRUCTURE(TB) 聚合街道设施拆成实例
├─ validate_instances.py   实例网格、颜色、点云、视频一致性检查
├─ make_grid.py            原视频/深度/语义分割/实例分割 2×2 田字格合并视频
├─ data/<tile>/            OSM 缓存、候选、路线 JSON/NPZ
└─ output/<tile>/          original/、metadata/、depth/、semantics/、instances/、grid/、contact_sheet、route_plan
```

相机参数对所有区块固定：右舵驾驶位（中心线右 0.35 m）、离路面 1.50 m、前/后 0° / 180°（俯仰 −4°）、左/右 ∓65°（俯仰 −8°）、8 m/s、60 fps、1920×1080。

## 深度视频

`render_depth.py` 读取 `output/<tile>/metadata/capture_report.json` 中的时间线和相机参数，逐帧用 Open3D（网格射线投射 / 点云投影）输出与 `original/*.mp4` 对齐的深度：

```powershell
python "Tile-based models/drive_views/render_depth.py" --tile 11-NW-19B
python "Tile-based models/drive_views/render_depth.py" --tile 11-NW-19B --views front --max-frames 120
python "Tile-based models/drive_views/render_depth.py" --tile 11-NW-19B --source pointcloud
```

默认几何是支撑标记点云的 **Individualised 稠密网格**（`Individualised models/download/<tile>_GLTF`），首次运行会合并并缓存为 `output/<tile>/depth/tile_mesh.ply`；没有该网格时自动回退到 `<tile>_pointcloud/points.ply`。`--source pointcloud` 可显式使用点云投影。网格模式默认对边缘和地面缺口做 inpaint/路面补洞；如需保留原始空洞，加 `--no-mesh-fill`。

输出：

```text
output/<tile>/depth/
├─ <view>_depth.mp4        彩色深度视频（1920×1080，60 fps）
├─ <view>_rgbd.mp4         RGB + 深度并排（1920×540，60 fps）
├─ <view>_overlay.mp4      RGB 与深度叠加
├─ frames/<view>/*.png     逐帧 16 位深度 PNG（默认渲染分辨率 960×540；0 = 无数据）
├─ camera_poses.csv        每帧相机位置、朝向和路线索引
├─ contact_sheet.jpg       四角度弯心深度拼图
├─ preview_<view>*.jpg     弯心深度预览
├─ tile_mesh.ply           合并后的区块网格缓存
└─ depth_report.json       参数、编码范围、覆盖率与文件清单
```

深度定义是相机前向 z 深度（米）。PNG 编码为 `0 = 无数据；1..65535 = encode_min + (code − 1) × scale_m`，默认 `0–300 m`，参数见 `depth_report.json`。PNG 默认保存渲染分辨率（960×540）；加 `--png-scale video` 可保存为 1920×1080。天空（视频顶部的黑色连通区域）不填深度，保留为无数据。

同一命令可复用到任何已完成 `capture_views.py` 且具有对应点云/Individualised 模型的区块。

## 语义视频

`render_semantics.py` 用与深度视频相同的相机时间线，从 `Individualised` 物体网格逐帧射线投射。类别**只使用区块 `Individualised models/download/<tile>_GLTF` 里已有的文件夹标签**，不新增 ROAD/PAVEMENT 之类自造标签：

| 标签（文件夹） | 颜色 |
|---|---|
| BUILDING | 砖红 |
| INFRASTRUCTURE | 琥珀 |
| INFRASTRUCTURE(TB) | 深蓝灰 |
| TERRAIN(TB) | 土棕 |
| VEGETATION(TB) | 绿 |
| WATERBODY | 蓝 |
| GENERIC | 灰（默认不渲染，见下） |

```powershell
python "Tile-based models/drive_views/semantic_scene.py"   --tile 11-NW-19B --rebuild
python "Tile-based models/drive_views/render_semantics.py"  --tile 11-NW-19B
python "Tile-based models/drive_views/validate_semantics.py" --tile 11-NW-19B
```

规则：

- 每个 glTF 物体直接继承所在文件夹的标签；`INFRASTRUCTURE(TB)` 和 `TERRAIN(TB)` 是两个独立标签，不会合并成统一的 ground。
- 灯杆、栏杆、挡墙、楼梯、天桥、高架路等位于 `INFRASTRUCTURE` 文件夹，保持琥珀色，不会被 TB 路面吸收。
- 所有同标签物体使用完全相同的颜色，同类物体之间不画任何分界线（包括建筑之间）；只有不同类别之间通过颜色区分。
- `GENERIC` 是覆盖其它层的 catch-all 几何，默认不渲染，避免把建筑底部和地面切成灰色碎片；需要完整输出所有文件夹时可加 `--include-generic`，此时使用官方 GENERIC 标签的灰色。
- 小型跨标签重叠结构（例如售货亭主体 + 雨棚）会合并为一个逻辑物体，并选择其中一个已有官方标签，不创建新标签。
- 地形网格默认下移 1.0 m（`--terrain-bias`），只用于避免 `TERRAIN(TB)` 与 `INFRASTRUCTURE(TB)` 共面时土棕色切碎路面；不改变标签或缓存坐标。
- 颜色先在 2× 超采样分辨率（1080p 输出时为 3840×2160）下逐像素赋予，再用 `INTER_AREA` 缩到 1920×1080，边缘抗锯齿。
- 叠加视频保留原视频亮度纹理（luminance-preserving tint），同一标签色相固定，同时保留门窗、路面标线等细节。

输出：

```text
output/<tile>/semantics/
├─ <view>_semantic.mp4       原视频 + 语义颜色叠加（默认 0.78 强度）
├─ <view>_segmentation.mp4   纯语义色块（黑色 = 天空/无数据）
├─ preview_<view>_*.jpg      首帧/中间帧/末帧预览
├─ contact_sheet_*.jpg       四方向中段拼图（语义/分割）
├─ cache/semantic_mesh_v3.*  物体组、官方标签、颜色、三角形缓存（可复用）
├─ validation/               抽样语义帧
├─ semantics_report.json     分组、覆盖率、类别像素比例、输出清单
└─ semantics_validation.json 网格/视频检查结果
```

常用参数：`--views front,left`、`--max-frames 120`、`--supersample 2`、`--overlay-alpha 0.78`、`--overlay-shade-min 0.42`、`--terrain-bias 1.0`、`--include-generic`、`--rebuild`、`--no-overlay`、`--no-segmentation`、`--no-legend`。语义模式不画同类接缝；`--seam-strength` / `--seam-width` 只影响实例模式。

`validate_semantics.py` 检查：每个三角形只属于一个组、每个官方标签只有一个固定颜色、抽样帧颜色能映射回网格、`INFRASTRUCTURE(TB)` / `TERRAIN(TB)` 没有小块碎片、渲染报告里有效深度像素的未标注比例接近 0、语义边界与图像梯度对齐。检查失败会返回非零退出码；图例区域和天空黑区不计入碎裂检查。

## 实例标签视频

实例标签使用同一套 Individualised 物体网格和相机时间线，但每个物体一个固定颜色，而不是每个类别一个颜色。颜色只在所属官方标签的色相族内选取（建筑 = 砖红/陶土/砂岩，基础设施 = 琥珀，TB 基础设施 = 蓝灰，地形 = 土棕，植被 = 苔绿，水体 = 蓝），整体保持低饱和，不会变成彩虹色。相邻或 2.5 m 内的物体会被调色板强制拉开色差（≥ 7 ΔE），只有远处不相邻的物体才允许复用颜色；一个物体的全部三角形共用一个实例颜色，物体之间画 4K 细接缝。小型跨标签重叠结构（例如售货亭主体 + 雨棚）仍合并为一个物理实例，避免同一个物体出现两种颜色。

```powershell
python "Tile-based models/drive_views/instance_scene.py"   --tile 11-NW-19B --rebuild
python "Tile-based models/drive_views/render_semantics.py"  --tile 11-NW-19B --label-kind instance
python "Tile-based models/drive_views/validate_instances.py" --tile 11-NW-19B

# 11-SW-8D 的交通灯/灯杆在 INFRASTRUCTURE(TB) 聚合层里，需要拆成街道设施实例
python "Tile-based models/drive_views/instance_scene.py"   --tile 11-SW-8D --rebuild --split-tb-furniture
python "Tile-based models/drive_views/render_semantics.py"  --tile 11-SW-8D --label-kind instance --split-tb-furniture
python "Tile-based models/drive_views/validate_instances.py" --tile 11-SW-8D
```

输出：

```text
output/<tile>/instances/
├─ <view>_instance.mp4              原视频 + 实例颜色叠加（默认 0.78 强度）
├─ <view>_instance_segmentation.mp4 纯实例色块（黑色 = 天空/无数据）
├─ preview_<view>_*.jpg             首帧/中间帧/末帧预览
├─ contact_sheet_instance*.jpg      四方向中段拼图（叠加/分割）
├─ timeline_instance*.jpg           四方向 × 抽样帧时间线
├─ cache/instance_mesh_v1.*         实例组、官方标签、颜色、三角形缓存（可复用）
├─ validation/                      抽样实例帧与单方向拼图
├─ instances_report.json            分组、覆盖率、类别像素比例、输出清单
└─ instances_validation.json        网格/颜色/点云/视频检查结果
```

常用参数与语义模式相同：`--views front,left`、`--max-frames 120`、`--supersample 2`、`--overlay-alpha 0.78`、`--overlay-shade-min 0.55`（实例模式默认）、`--seam-strength 0.65`（实例模式默认）、`--seam-width 1`、`--terrain-bias 1.0`、`--include-generic`、`--split-tb-furniture`、`--rebuild`、`--no-overlay`、`--no-segmentation`、`--no-legend`、`--out-dir`。

对于把交通灯、灯杆、指示牌放在 `INFRASTRUCTURE(TB)` 聚合层的区块（例如 11-SW-8D），构建和渲染时都要加 `--split-tb-furniture`。它按 2m 网格估计局部地面，只保留离地 ≥0.5m 的三角形，按 0.6m 包围盒邻近合并同一灯杆/灯头/牌面，再把离地 ≥1m、占地 ≤20m² 的簇拆成街道设施实例；道路、人行道和低矮路面标线仍留在原来的地面实例，不会被切碎。子实例标签形如 `I337501560001062A1|F0001`，通过 `component_of` 保留官方父物体 ID，类别仍然是 `INFRASTRUCTURE(TB)`，不是新类别。

`validate_instances.py` 检查：每个三角形只属于一个实例、每个实例只有一个固定颜色且颜色来自本类调色板、相邻/近距离实例色差达标、每个官方物体 id 只出现在一个实例、点云 `instances.csv` 的语义与 Individualised 标签一致、抽样帧与重新射线投射的实例图一致、每个可见实例在帧内保持单色、没有大块误标/缺失、连续抽样帧颜色稳定、实例边界与图像梯度对齐。

说明：实例颜色为了可读性会在同类别内做轻微深浅变化，远处不相邻的物体允许复用同一颜色；这不是语义类别颜色，也不影响“一个物体一个颜色”。点云里没有的 fallback/detected 建筑不会凭空创造 Individualised 标签；实例几何和标签都以 Individualised 为准，点云只做对齐检查。

同一命令可复用到任何具有 `<tile>_GLTF`、`<tile>_pointcloud/instances.csv` 和 `capture_views.py` 输出的区块。11-SW-8D 需要先用同一套流程生成 Individualised 语义网格。

说明：语义来自静态 3D 地图/点云，行驶中的车辆、行人等动态物体不在点云里；叠加视频中它们保留原视频纹理，纯分割视频只表达静态地图。纯分割视频里的黑色是天空或没有静态几何的区域。

11-SW-8D 的四个原始视频在重构后未重新渲染，SHA-256 与重构前一致。

## 田字格合并视频

`make_grid.py` 把同一视角的四个视频逐帧合并为 2×2 田字格：左上原视频、右上深度视频、左下语义分割视频、右下实例分割视频。默认取 `<view>_segmentation.mp4` 和 `<view>_instance_segmentation.mp4`；输入路径遵循本管线固定目录，视角列表读取 `metadata/capture_report.json`，区块名是唯一参数，因此任何已生成四类视频的区块都可直接复用。

```powershell
python "Tile-based models/drive_views/make_grid.py" --tile 11-SW-8D
python "Tile-based models/drive_views/make_grid.py" --tile 11-SW-8D --views front --scale 0.5
python "Tile-based models/drive_views/make_grid.py" --tile 11-NW-19B
```

默认每个象限保持 1920×1080 原始分辨率，合并输出 3840×2160 / 60 fps；`--scale 0.5` 输出 1920×1080（每象限 960×540）。需要叠加原视频纹理的版本时可加 `--semantic-kind overlay` 和/或 `--instance-kind overlay`。其他参数：`--views front,left`、`--max-frames 120`、`--no-labels`、`--out-dir`。

输出：

```text
output/<tile>/grid/
├─ <view>_grid.mp4              四个视角各自的 2×2 田字格视频（当前区块：3840×2160，60 fps）
├─ preview_<view>_*.jpg         首帧/中间帧/末帧预览
├─ contact_sheet_grid.jpg       四视角中间帧拼图
└─ grid_report.json             布局、设置、来源、分辨率、帧数与输出清单
```
