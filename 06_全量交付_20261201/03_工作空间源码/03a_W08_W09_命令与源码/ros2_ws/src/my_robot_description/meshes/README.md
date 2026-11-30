# meshes/ —— 放 .stl / .dae 网格文件

本课程 demo_bot **不依赖任何外部网格文件**，全部用基本图元建模
（box / cylinder / sphere），原因有三：

1. 换机器不用拷资源，`git clone` 即跑，不会出现 `No such file: package://.../base.stl`；
2. RViz 与 Gazebo 对同一网格的材质处理不同，纯图元能保证两边颜色一致；
3. 学生第一次写 URDF 时，图元能让他们专注在 `origin` / `axis` / `limit` 上。

如果你要换成真实网格，写法是：

```xml
<link name="base_link">
  <visual>
    <geometry>
      <mesh filename="package://my_robot_description/meshes/base.stl" scale="1 1 1"/>
    </geometry>
  </visual>
</link>
```

三条硬规则：

- 路径必须写 `package://<包名>/...`，**不能写相对路径**，否则只能在工作空间根目录下跑；
- 单位是**米**，多数 CAD 导出是毫米，要 `scale="0.001 0.001 0.001"`；
- 网格本身不含材质时，`<material>` 必须写在 `<visual>` 里面，不能只写在文件顶部。

放进来之后要重新 `colcon build`，因为 `install(DIRECTORY meshes ...)` 才生效。
