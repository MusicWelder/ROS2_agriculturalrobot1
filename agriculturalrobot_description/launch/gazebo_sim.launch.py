# 导入launch模块，用于构建ROS 2的启动描述
import launch
# 导入launch_ros模块，用于创建ROS 2节点相关的启动动作
import launch_ros
# 从ament_index_python.packages导入get_package_share_directory，用于获取功能包的安装路径
from ament_index_python.packages import get_package_share_directory
# 导入PythonLaunchDescriptionSource，用于加载Python格式的launch文件
from launch.launch_description_sources import PythonLaunchDescriptionSource

# 定义生成启动描述的函数（ROS 2 launch文件的核心入口）
def generate_launch_description():
    # 定义机器人在模型中的名称（用于Gazebo中识别实体）
    robot_name_in_model = "agriculturalrobot"
    # 获取agriculturalrobot_description功能包的安装路径（用于定位URDF和世界文件）
    urdf_tutorial_path = get_package_share_directory('agriculturalrobot_description')
    # 拼接默认的机器人模型路径（URDF/Xacro文件）
    default_model_path = urdf_tutorial_path + '/urdf/agriculturalrobot/agriculturalrobot.urdf.xacro'
    # 拼接默认的Gazebo世界文件路径（自定义场景）
    default_world_path = urdf_tutorial_path + '/world/room.world'
    
    # 声明一个启动参数"model"，默认值为上面定义的模型路径，描述为"URDF的绝对路径"
    # 作用：允许用户启动时通过"--model 路径"自定义机器人模型
    action_declare_arg_mode_path = launch.actions.DeclareLaunchArgument(
        name='model', default_value=str(default_model_path),
        description='URDF 的绝对路径')
    
    # 生成机器人描述参数（将Xacro文件解析为URDF字符串）
    # 原理：通过xacro命令处理LaunchConfiguration获取的"model"参数（可能是用户输入的路径），输出URDF字符串
    robot_description = launch_ros.parameter_descriptions.ParameterValue(
        launch.substitutions.Command(
            ['xacro ', launch.substitutions.LaunchConfiguration('model')]),  # 执行"xacro 模型路径"命令 
        value_type=str)  # 参数值类型为字符串
    
    # 创建robot_state_publisher节点（发布机器人状态，包括TF变换）
    # 功能：将机器人模型的URDF信息发布到/robot_description话题，并计算关节变换关系
    robot_state_publisher_node = launch_ros.actions.Node(
        package='robot_state_publisher',  # 节点所属功能包
        executable='robot_state_publisher',  # 节点可执行文件名
        parameters=[{'robot_description': robot_description}]  # 传入机器人描述参数
    )

    # 通过IncludeLaunchDescription包含Gazebo的启动文件（启动Gazebo仿真环境）
    launch_gazebo = launch.actions.IncludeLaunchDescription(
        # 指定要包含的launch文件路径：gazebo_ros功能包中的gazebo.launch.py
        PythonLaunchDescriptionSource([get_package_share_directory(
            'gazebo_ros'), '/launch', '/gazebo.launch.py']),
        # 向Gazebo传递启动参数：指定世界文件路径和输出详细日志
        launch_arguments=[('world', default_world_path),('verbose','true')]
    )
    
    # 创建spawn_entity节点（请求Gazebo加载机器人模型）
    # 功能：从/robot_description话题读取URDF模型，在Gazebo中生成名为robot_name_in_model的实体
    spawn_entity_node = launch_ros.actions.Node(
        package='gazebo_ros',  # 节点所属功能包
        executable='spawn_entity.py',  # 节点可执行文件名
        arguments=['-topic', '/robot_description',  # 从/robot_description话题获取模型
                   '-entity', robot_name_in_model, ])  # 生成的实体名称
    
    # 定义加载并激活joint_state_broadcaster控制器的动作
    # 功能：通过ros2 control命令加载关节状态广播器（用于发布关节位置/速度等信息）
    load_joint_state_controller = launch.actions.ExecuteProcess(
        cmd=['ros2', 'control', 'load_controller', '--set-state', 'active',
            'agriculturalrobot_joint_state_broadcaster'],  # 执行的命令
        output='screen')  # 输出日志到屏幕

    # 定义加载并激活fishbot_effort_controller控制器的动作（当前代码中未使用，仅定义）
    # 功能：加载力控控制器（用于控制关节力/力矩）
    load_fishbot_effort_controller = launch.actions.ExecuteProcess(
        cmd=['ros2', 'control', 'load_controller', '--set-state', 'active','agriculturalrobot_effort_controller'], 
        output='screen')
    
    # 定义加载并激活差速驱动控制器的动作
    # 功能：加载差速驱动控制器（用于控制机器人移动，处理左右轮速度）
    load_fishbot_diff_drive_controller = launch.actions.ExecuteProcess(
        cmd=['ros2', 'control', 'load_controller', '--set-state', 'active','agriculturalrobot_diff_drive_controller'], 
        output='screen')

    # # 加载并激活四轮差速驱动控制器
    # load_four_wheel_diff_drive_controller = launch.actions.ExecuteProcess(
    #     cmd=['ros2', 'control', 'load_controller', '--set-state', 'active', 
    #         'four_wheel_diff_drive_controller'],
    #     output='screen'
    # )
    
    # 返回启动描述（包含所有要执行的动作和节点）
    return launch.LaunchDescription([
        action_declare_arg_mode_path,  # 声明"model"参数
        robot_state_publisher_node,  # 启动机器人状态发布器
        launch_gazebo,  # 启动Gazebo环境
        spawn_entity_node,  # 在Gazebo中加载机器人模型
        
        # 注册事件处理器：当spawn_entity_node（加载机器人）完成后，执行加载关节状态控制器
        launch.actions.RegisterEventHandler(
            event_handler=launch.event_handlers.OnProcessExit(
                target_action=spawn_entity_node,  # 监听的目标动作
                on_exit=[load_joint_state_controller],)  # 目标动作退出后执行的动作
            ),
        
        # 注册事件处理器：当关节状态控制器加载完成后，执行加载差速驱动控制器
        launch.actions.RegisterEventHandler(
        event_handler=launch.event_handlers.OnProcessExit(
            target_action=load_joint_state_controller,  # 监听关节状态控制器加载动作
            on_exit=[load_fishbot_diff_drive_controller],
                ),  # 完成后加载差速驱动控制器
            ),
    ])


