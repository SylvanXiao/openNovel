# -*- coding: utf-8 -*-
import io, os
T = os.path.join(os.environ['TEMP'])
def w(name, content):
    io.open(os.path.join(T, name), 'wb').write(content.encode('utf-8'))

w('e6.txt', '<p><b>任务中心</b>：筛选条（全部 / 进行中 / 排队 / 已完成 / 阻塞 + 搜索 + 新建）→ 全量任务表（任务 / 阶段 / 伙伴 / 档位 / 模型 / 状态 / 进度·截止 / 操作）→ 点任务行右滑详情面板（含该任务的工作对话，可一键打开完整对话；操作：暂停 / 改派 / 归档）。<b>对话</b>：会话列表（新建 / 搜索 / 进行中·归档分组 / 多会话并行切换）+ 聊天窗（伙伴消息 / 我的消息分列，上下文注入，@伙伴 转派任务）。</p>')
print('e6 ready')
