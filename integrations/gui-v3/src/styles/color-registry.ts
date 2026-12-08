/** 写死颜色登记表（唯一合法出口）。
 *
 * 规则：`src/**` 的 CSS/TS/TSX 里出现的颜色字面量，只允许落在两类位置——
 *   1. index.css 的 token 定义区（:root / light / 共享材质 / 墙纸调色板）；
 *   2. 本表登记的「确属设计如此」的字面量（文件 + 具体字面量 + 理由）。
 * 新增写死颜色必须先在这里登记理由；test_design_system.mjs 会扫描源码对表。
 *
 * 为什么这些不能用 token：
 *  - 应用图标是品牌身份（每个 App 的固定渐变），主题切换不应改变图标身份；
 *  - 3D 星图的辉光是 canvas 直接画的叠加色，CSS 变量进不了 WebGL/Canvas 渐变。
 */
export type ColorRegistryEntry = {
  file: string
  literals: string[]
  reason: string
}

export const COLOR_REGISTRY: ColorRegistryEntry[] = [
  {
    file: 'src/components/kit.tsx',
    literals: [
      '#007aff', '#0a6b8a', '#0a7a2f', '#0a84ff', '#0b0b2a', '#1f3300', '#28a745',
      '#30b0c7', '#34c759', '#3a3a8c', '#4b5c8f', '#5ac8fa', '#5be37d', '#5e5ce6',
      '#64d2ff', '#6c6c72', '#70d7ff', '#7aa000', '#9a6212', '#a11d16', '#a9b8d6',
      '#b35f00', '#b8b8be', '#bf5af2', '#c28b00', '#c77dff', '#d6336c', '#d7f56a',
      '#d9731a', '#e8bd7d', '#eef0f4', '#ff2d55', '#ff3b30', '#ff453a', '#ff8a80',
      '#7dd3fc', '#0369a1', '#f0abfc', '#a21caf',
      '#ff9ac2', '#ff9f0a', '#ffb35c', '#ffd60a', '#ffe066', '#fff', '#ffffff',
    ],
    reason: '应用图标品牌渐变 / 前景色：每个 App 的固定身份色，不随深浅主题改变（图标不是界面表面）。',
  },
  {
    file: 'src/components/HomeScreen.tsx',
    literals: ['#64d2ff', '#0a84ff'],
    reason: '「经典版」入口复用 v0.3 的品牌图标渐变（与 kit.tsx 同一身份，不是新色）。',
  },
  {
    file: 'index.html',
    literals: ['%235ac8fa', '%235856d6', '%23fff'],
    reason: '站点 favicon（浏览器标签图标）品牌渐变，与 kit.tsx 应用图标同族；不是界面表面。',
  },
  {
    file: 'src/views/NebulaScene.tsx',
    literals: [
      'rgba(255,255,255,1)', 'rgba(255,255,255,0.55)', 'rgba(255,255,255,0)',
      '0x030509', '0x7dd3fc', '0x818cf8',
    ],
    reason: '3D 星图 canvas 的星点辉光与画布底色（CanvasGradient / THREE.Color 只能吃具体色值，CSS 变量无法进入 Canvas/WebGL）；画布恒暗是沉浸面约定。',
  },
  {
    file: 'src/views/BlackHole.tsx',
    literals: ['0x7dd3fc'],
    reason: 'WebGL 线材质色（THREE.LineBasicMaterial 吃数值色值，CSS 变量无法进入 WebGL）；与星图同族的冷青辉光。',
  },
  {
    file: 'src/views/LineageView.tsx',
    literals: ['0x010608'],
    reason: 'WebGL 场景底色（THREE.Color 数值色值，CSS 变量无法进入 WebGL）；血缘 3D 画布恒暗。',
  },
]
