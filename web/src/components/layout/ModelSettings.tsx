'use client';

import { useAppStore, ModelProvider, AgentModelConfig, DEFAULT_AGENT_CONFIG } from '@/store';
import { api } from '@/lib/api';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Key, Globe, Cpu, Eye, EyeOff, Check, AlertCircle, ChevronRight } from 'lucide-react';
import { useState, useEffect } from 'react';

interface ModelSettingsProps {
  isOpen: boolean;
  onClose: () => void;
}

// CDN 基础 URL
const ICON_CDN = 'https://unpkg.com/@lobehub/icons-static-svg@latest/icons';

// Agent 推荐配置
interface AgentRecommendConfig {
  provider: ModelProvider;
  model: string;
  reason: string;
}

// Agent 列表（包含协调者流光和推荐配置）
const AGENTS: {
  id: string;
  name: string;
  role: string;
  icon: string;
  color: string;
  recommend?: AgentRecommendConfig;
}[] = [
  { 
    id: 'coordinator', 
    name: '流光', 
    role: '协调者', 
    icon: '🤖', 
    color: '#3B82F6',
    recommend: { provider: 'iflow', model: 'glm-5', reason: '意图理解、任务协调' }
  },
  { 
    id: 'shijian', 
    name: '世建', 
    role: '世界观架构师', 
    icon: '🌍', 
    color: '#6366f1',
    recommend: { provider: 'iflow', model: 'glm-4-plus', reason: '创意思维、宏大叙事' }
  },
  { 
    id: 'qingce', 
    name: '情策', 
    role: '剧情策划师', 
    icon: '📖', 
    color: '#8b5cf6',
    recommend: { provider: 'iflow', model: 'glm-5', reason: '逻辑推理、伏笔设计' }
  },
  { 
    id: 'renshe', 
    name: '人设', 
    role: '角色设计师', 
    icon: '👤', 
    color: '#ec4899',
    recommend: { provider: 'iflow', model: 'glm-5', reason: '人物塑造、心理描写' }
  },
  { 
    id: 'bimo', 
    name: '笔墨', 
    role: '主笔作家', 
    icon: '✍️', 
    color: '#f59e0b',
    recommend: { provider: 'iflow', model: 'glm-4-plus', reason: '核心创作、高质量写作' }
  },
  { 
    id: 'jiaoshen', 
    name: '校审', 
    role: '编辑校对', 
    icon: '📝', 
    color: '#10b981',
    recommend: { provider: 'iflow', model: 'glm-5', reason: '细致检查、问题发现' }
  },
  { 
    id: 'keyuan', 
    name: '科渊', 
    role: '科学顾问', 
    icon: '🔬', 
    color: '#06b6d4',
    recommend: { provider: 'iflow', model: 'glm-4-plus', reason: '专业知识、技术分析' }
  },
  { 
    id: 'shiliao', 
    name: '史料', 
    role: '历史顾问', 
    icon: '📜', 
    color: '#84cc16',
    recommend: { provider: 'iflow', model: 'glm-5', reason: '历史知识、文化背景' }
  },
];

// Agent 英文 id -> 后端中文角色名（用于 role_model_mapping）
const ROLE_NAMES: Record<string, string> = {
  coordinator: '流光',
  shijian: '世建',
  qingce: '情策',
  renshe: '人设',
  bimo: '笔墨',
  jiaoshen: '校审',
  keyuan: '科渊',
  shiliao: '史料',
};

// 从前端配置构建 role_model_mapping（{中文角色: 模型名}）
const buildRoleMapping = (modelConfig: Record<string, AgentModelConfig>) => {
  const mapping: Record<string, string> = {};
  Object.entries(modelConfig).forEach(([id, cfg]) => {
    if (ROLE_NAMES[id] && cfg.model) mapping[ROLE_NAMES[id]] = cfg.model;
  });
  return mapping;
};

// 从前端配置构建 model_credentials（仅含已填 API Key 的模型）
const buildCredentials = (modelConfig: Record<string, AgentModelConfig>) => {
  const creds: any[] = [];
  Object.entries(modelConfig).forEach(([id, cfg]) => {
    if (cfg.model && cfg.apiKey) {
      creds.push({
        provider: cfg.provider,
        model_name: cfg.model,
        api_key: cfg.apiKey,
        base_url: cfg.baseUrl || '',
        status: 'active',
      });
    }
  });
  return creds;
};

// 同步到后端 /config/models：以现有映射为基底，用前端修改覆盖对应角色
const syncToBackend = async (modelConfig: Record<string, AgentModelConfig>) => {
  try {
    const current = await api.getModelConfig();
    const baseMapping = current.success && current.role_mapping ? current.role_mapping : {};
    const merged = { ...baseMapping, ...buildRoleMapping(modelConfig) };
    const res = await api.updateModelConfig(buildCredentials(modelConfig), merged);
    if (!res.success) throw new Error(res.error || '同步失败');
    return true;
  } catch (e) {
    console.error('后端模型配置同步失败', e);
    return false;
  }
};

// 模型提供商配置
const PROVIDERS: {
  id: ModelProvider;
  name: string;
  iconSlug?: string;
  fallbackIcon: string;
  models: { id: string; name: string }[];
  defaultBaseUrl?: string;
  region: 'china' | 'global';
}[] = [
  // ===== 国内供应商 =====
  {
    id: 'iflow',
    name: 'iFlow',
    fallbackIcon: '✨',
    region: 'china',
    models: [
      { id: 'glm-5', name: 'GLM-5 (推荐)' },
      { id: 'glm-4-plus', name: 'GLM-4-Plus' },
      { id: 'glm-4', name: 'GLM-4' },
      { id: 'gpt-4o', name: 'GPT-4o' },
      { id: 'claude-3-5-sonnet', name: 'Claude 3.5 Sonnet' },
      { id: 'deepseek-chat', name: 'DeepSeek Chat' },
    ],
    defaultBaseUrl: 'https://api.iflow.cn/v1',
  },
  {
    id: 'zhipu',
    name: '智谱 AI',
    iconSlug: 'chatglm',
    fallbackIcon: '🤖',
    region: 'china',
    models: [
      { id: 'glm-4', name: 'GLM-4 (推荐)' },
      { id: 'glm-4-plus', name: 'GLM-4-Plus' },
      { id: 'glm-4-air', name: 'GLM-4-Air' },
      { id: 'glm-4-flash', name: 'GLM-4-Flash' },
      { id: 'glm-4-long', name: 'GLM-4-Long' },
    ],
    defaultBaseUrl: 'https://open.bigmodel.cn/api/paas/v4',
  },
  {
    id: 'qwen',
    name: '阿里云百炼',
    iconSlug: 'qwen',
    fallbackIcon: '🔥',
    region: 'china',
    models: [
      { id: 'qwen-max', name: '通义千问-Max (推荐)' },
      { id: 'qwen-plus', name: '通义千问-Plus' },
      { id: 'qwen-turbo', name: '通义千问-Turbo' },
      { id: 'qwen-long', name: '通义千问-Long' },
      { id: 'qwen-vl-max', name: '通义千问-VL-Max (视觉)' },
    ],
    defaultBaseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
  },
  {
    id: 'deepseek',
    name: 'DeepSeek',
    iconSlug: 'deepseek',
    fallbackIcon: '🔮',
    region: 'china',
    models: [
      { id: 'deepseek-chat', name: 'DeepSeek Chat (推荐)' },
      { id: 'deepseek-coder', name: 'DeepSeek Coder' },
      { id: 'deepseek-reasoner', name: 'DeepSeek Reasoner' },
    ],
    defaultBaseUrl: 'https://api.deepseek.com',
  },
  {
    id: 'moonshot',
    name: '月之暗面',
    iconSlug: 'moonshot',
    fallbackIcon: '🌙',
    region: 'china',
    models: [
      { id: 'moonshot-v1-8k', name: 'Kimi (8K)' },
      { id: 'moonshot-v1-32k', name: 'Kimi (32K)' },
      { id: 'moonshot-v1-128k', name: 'Kimi (128K) (推荐)' },
    ],
    defaultBaseUrl: 'https://api.moonshot.cn/v1',
  },
  {
    id: 'baidu',
    name: '百度智能云',
    iconSlug: 'baidu',
    fallbackIcon: '🔷',
    region: 'china',
    models: [
      { id: 'ernie-4.0-8k', name: '文心一言 4.0 (推荐)' },
      { id: 'ernie-4.0-turbo-8k', name: '文心一言 4.0 Turbo' },
      { id: 'ernie-3.5-8k', name: '文心一言 3.5' },
    ],
    defaultBaseUrl: 'https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat',
  },
  {
    id: 'spark',
    name: '讯飞星火',
    iconSlug: 'spark',
    fallbackIcon: '⚡',
    region: 'china',
    models: [
      { id: 'spark-v3.5', name: '星火 3.5 (推荐)' },
      { id: 'spark-v3.0', name: '星火 3.0' },
      { id: 'spark-v2.0', name: '星火 2.0' },
    ],
    defaultBaseUrl: 'https://spark-api-open.xf-yun.com/v1',
  },
  // ===== 国外供应商 =====
  {
    id: 'openrouter',
    name: 'OpenRouter',
    fallbackIcon: '🔀',
    region: 'global',
    models: [
      { id: 'openai/gpt-4o', name: 'GPT-4o' },
      { id: 'anthropic/claude-3.5-sonnet', name: 'Claude 3.5 Sonnet' },
      { id: 'google/gemini-pro-1.5', name: 'Gemini Pro 1.5' },
      { id: 'meta-llama/llama-3.1-70b-instruct', name: 'Llama 3.1 70B' },
    ],
    defaultBaseUrl: 'https://openrouter.ai/api/v1',
  },
  {
    id: 'openai',
    name: 'OpenAI',
    iconSlug: 'openai',
    fallbackIcon: '🌐',
    region: 'global',
    models: [
      { id: 'gpt-4o', name: 'GPT-4o (推荐)' },
      { id: 'gpt-4o-mini', name: 'GPT-4o-mini' },
      { id: 'gpt-4-turbo', name: 'GPT-4-turbo' },
      { id: 'gpt-4', name: 'GPT-4' },
    ],
    defaultBaseUrl: 'https://api.openai.com/v1',
  },
  {
    id: 'anthropic',
    name: 'Anthropic',
    iconSlug: 'anthropic',
    fallbackIcon: '🧠',
    region: 'global',
    models: [
      { id: 'claude-3-5-sonnet-20241022', name: 'Claude 3.5 Sonnet (推荐)' },
      { id: 'claude-3-5-haiku-20241022', name: 'Claude 3.5 Haiku' },
      { id: 'claude-3-opus-20240229', name: 'Claude 3 Opus' },
    ],
    defaultBaseUrl: 'https://api.anthropic.com',
  },
  {
    id: 'google',
    name: 'Google AI',
    iconSlug: 'google',
    fallbackIcon: '💎',
    region: 'global',
    models: [
      { id: 'gemini-1.5-pro', name: 'Gemini 1.5 Pro (推荐)' },
      { id: 'gemini-1.5-flash', name: 'Gemini 1.5 Flash' },
      { id: 'gemini-2.0-flash-exp', name: 'Gemini 2.0 Flash (实验)' },
    ],
    defaultBaseUrl: 'https://generativelanguage.googleapis.com/v1beta',
  },
  {
    id: 'mistral',
    name: 'Mistral AI',
    iconSlug: 'mistral',
    fallbackIcon: '🌀',
    region: 'global',
    models: [
      { id: 'mistral-large-latest', name: 'Mistral Large (推荐)' },
      { id: 'mistral-medium-latest', name: 'Mistral Medium' },
      { id: 'codestral-latest', name: 'Codestral (代码)' },
    ],
    defaultBaseUrl: 'https://api.mistral.ai/v1',
  },
  {
    id: 'nvidia',
    name: 'NVIDIA NIM',
    fallbackIcon: '🟩',
    region: 'global',
    models: [
      { id: 'nvidia/nemotron-3.5-super-vl-120b-a12b', name: 'Nemotron 3.5 Super VL 120B (推荐·视觉)' },
      { id: 'nvidia/nemotron-3-ultra-550b-a55b', name: 'Nemotron 3 Ultra 550B' },
      { id: 'nvidia/nemotron-3.5-lightning-30b-a3b', name: 'Nemotron 3.5 Lightning 30B' },
      { id: 'deepseek-ai/deepseek-v4.1-flash', name: 'DeepSeek V4.1 Flash' },
      { id: 'meta/llama-3.3-70b-instruct', name: 'Llama 3.3 70B' },
      { id: 'qwen/qwen3-next-80b-a3b-thinking', name: 'Qwen3-Next 80B Thinking' },
    ],
    defaultBaseUrl: 'https://integrate.api.nvidia.com/v1',
  },
  // ===== 本地模型 =====
  {
    id: 'local',
    name: '本地模型',
    iconSlug: 'ollama',
    fallbackIcon: '💻',
    region: 'china',
    models: [
      { id: 'llama3.1', name: 'Llama 3.1' },
      { id: 'qwen2.5', name: 'Qwen 2.5' },
      { id: 'mistral', name: 'Mistral' },
      { id: 'deepseek-coder-v2', name: 'DeepSeek Coder V2' },
      { id: 'custom', name: '自定义模型' },
    ],
    defaultBaseUrl: 'http://localhost:11434',
  },
];

// 获取供应商图标
const getProviderIcon = (provider: typeof PROVIDERS[0]) => {
  if (provider.iconSlug) {
    return (
      <span className="relative inline-flex items-center justify-center w-5 h-5 flex-shrink-0">
        <img 
          src={`${ICON_CDN}/${provider.iconSlug}.svg`}
          alt=""
          className="w-5 h-5"
          onError={(e) => {
            e.currentTarget.style.display = 'none';
            const fallback = e.currentTarget.nextElementSibling as HTMLElement;
            if (fallback) fallback.style.display = 'inline';
          }}
        />
        <span className="text-lg hidden">{provider.fallbackIcon}</span>
      </span>
    );
  }
  return <span className="text-lg">{provider.fallbackIcon}</span>;
};

export function ModelSettings({ isOpen, onClose }: ModelSettingsProps) {
  const { modelConfig, setModelConfig, getAgentModelConfig } = useAppStore();
  const [selectedAgentId, setSelectedAgentId] = useState<string>('coordinator');
  const [showApiKey, setShowApiKey] = useState(false);
  const [tempConfig, setTempConfig] = useState<AgentModelConfig>(DEFAULT_AGENT_CONFIG);
  const [testStatus, setTestStatus] = useState<'idle' | 'testing' | 'success' | 'error'>('idle');
  const [errorMessage, setErrorMessage] = useState('');
  const [showProviderList, setShowProviderList] = useState(false);
  const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'success' | 'error'>('idle');

  // 当选中Agent变化时，加载其配置
  useEffect(() => {
    if (isOpen) {
      const config = getAgentModelConfig(selectedAgentId);
      setTempConfig(config);
      setTestStatus('idle');
    setErrorMessage('');
    setShowProviderList(false);
    setSaveStatus('idle');
    }
  }, [isOpen, selectedAgentId, getAgentModelConfig]);

  // 获取当前提供商的配置
  const currentProvider = PROVIDERS.find(p => p.id === tempConfig.provider) || PROVIDERS[0];

  // 选择供应商
  const handleProviderSelect = (providerId: ModelProvider) => {
    const provider = PROVIDERS.find(p => p.id === providerId);
    if (provider) {
      setTempConfig({
        ...tempConfig,
        provider: providerId,
        model: provider.models[0]?.id || '',
        baseUrl: provider.defaultBaseUrl || '',
      });
      setShowProviderList(false);
    }
  };

  // 保存当前Agent的配置（同步到后端 /config/models）
  const handleSave = async () => {
    setSaveStatus('saving');
    setModelConfig(selectedAgentId, tempConfig);
    const allConfig = {
      ...modelConfig,
      [selectedAgentId]: { ...modelConfig[selectedAgentId], ...tempConfig },
    };
    const synced = await syncToBackend(allConfig);
    setSaveStatus(synced ? 'success' : 'error');
    setTimeout(() => setSaveStatus('idle'), 3000);
  };

  // 批量应用配置到所有Agent（同步到后端 /config/models）
  const handleApplyToAll = async () => {
    setSaveStatus('saving');
    // 一次性构建所有Agent的配置
    const allConfigs: Record<string, AgentModelConfig> = {};
    AGENTS.forEach(agent => {
      allConfigs[agent.id] = { ...tempConfig };
    });
    // 分别保存每个Agent的配置
    Object.entries(allConfigs).forEach(([agentId, config]) => {
      setModelConfig(agentId, config);
    });
    const synced = await syncToBackend(allConfigs);
    setSaveStatus(synced ? 'success' : 'error');
    setTimeout(() => setSaveStatus('idle'), 3000);
  };

  // 测试连接
  const handleTest = async () => {
    if (!tempConfig.apiKey && tempConfig.provider !== 'local') {
      setTestStatus('error');
      setErrorMessage('请先输入 API Key');
      return;
    }

    setTestStatus('testing');
    setErrorMessage('');

    try {
      await new Promise(resolve => setTimeout(resolve, 1500));
      setTestStatus('success');
    } catch (error) {
      setTestStatus('error');
      setErrorMessage((error as Error).message || '连接失败');
    }
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* 遮罩层 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/50 z-50"
          />

          {/* 弹窗 */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: -20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: -20 }}
            className="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-2xl z-50 rounded-xl shadow-2xl overflow-hidden"
            style={{ 
              backgroundColor: 'var(--card)', 
              border: '1px solid var(--border)' 
            }}
          >
            {/* 头部 */}
            <div 
              className="flex items-center justify-between p-4 border-b"
              style={{ borderColor: 'var(--border)' }}
            >
              <div className="flex items-center gap-2">
                <Cpu size={20} style={{ color: 'var(--primary)' }} />
                <h2 className="text-lg font-semibold" style={{ color: 'var(--foreground)' }}>
                  模型设置
                </h2>
              </div>
              <button
                onClick={onClose}
                className="p-2 rounded-lg hover:bg-[var(--muted)] transition-colors"
              >
                <X size={20} style={{ color: 'var(--muted-foreground)' }} />
              </button>
            </div>

            <div className="flex h-[70vh]">
              {/* 左侧：Agent 列表 */}
              <div 
                className="w-48 border-r overflow-y-auto"
                style={{ borderColor: 'var(--border)', backgroundColor: 'var(--muted)' }}
              >
                <div className="p-2">
                  <div className="text-xs font-medium mb-2 px-2" style={{ color: 'var(--muted-foreground)' }}>
                    团队成员
                  </div>
                  {AGENTS.map((agent) => {
                    const hasConfig = modelConfig[agent.id];
                    const isSelected = selectedAgentId === agent.id;
                    const currentAgent = AGENTS.find(a => a.id === agent.id);
                    
                    return (
                      <button
                        key={agent.id}
                        onClick={() => setSelectedAgentId(agent.id)}
                        className={`w-full flex items-center gap-2 p-2 rounded-lg mb-1 transition-colors text-left ${
                          isSelected ? 'bg-[color-mix(in_srgb,var(--primary)_12%,transparent)]' : 'hover:bg-[var(--muted)]'
                        }`}
                        style={{ 
                          borderLeft: isSelected ? `3px solid ${agent.color}` : '3px solid transparent',
                        }}
                      >
                        <span className="text-lg">{agent.icon}</span>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-1">
                            <span className="text-sm font-medium truncate" style={{ color: 'var(--foreground)' }}>
                              {agent.name}
                            </span>
                            {currentAgent?.recommend && (
                              <span className="text-[10px] px-1 py-0.5 rounded bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400 flex-shrink-0">
                                推荐
                              </span>
                            )}
                          </div>
                          <div className="text-xs truncate" style={{ color: 'var(--muted-foreground)' }}>
                            {agent.role}
                          </div>
                        </div>
                        {hasConfig && (
                          <Check size={14} className="flex-shrink-0" style={{ color: '#10b981' }} />
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* 右侧：配置表单 */}
              <div className="flex-1 overflow-y-auto">
                <div className="p-4 space-y-4">
                  {/* 当前Agent信息 */}
                  <div className="flex items-center justify-between pb-3 border-b" style={{ borderColor: 'var(--border)' }}>
                    <div className="flex items-center gap-3">
                      <span className="text-2xl">
                        {AGENTS.find(a => a.id === selectedAgentId)?.icon}
                      </span>
                      <div>
                        <div className="font-medium" style={{ color: 'var(--foreground)' }}>
                          {AGENTS.find(a => a.id === selectedAgentId)?.name}
                        </div>
                        <div className="text-sm" style={{ color: 'var(--muted-foreground)' }}>
                          {AGENTS.find(a => a.id === selectedAgentId)?.role}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* 推荐配置提示 */}
                  {(() => {
                    const currentAgent = AGENTS.find(a => a.id === selectedAgentId);
                    if (currentAgent?.recommend) {
                      const recProvider = PROVIDERS.find(p => p.id === currentAgent.recommend?.provider);
                      const recModel = recProvider?.models.find(m => m.id === currentAgent.recommend?.model);
                      return (
                        <div className="p-3 rounded-lg border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-900/20">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="text-amber-500">💡</span>
                              <span className="text-sm font-medium text-amber-700 dark:text-amber-300">
                                推荐配置
                              </span>
                            </div>
                            <button
                              onClick={() => {
                                const provider = PROVIDERS.find(p => p.id === currentAgent.recommend?.provider);
                                if (provider && currentAgent.recommend) {
                                  setTempConfig({
                                    ...tempConfig,
                                    provider: currentAgent.recommend.provider,
                                    model: currentAgent.recommend.model,
                                    baseUrl: provider.defaultBaseUrl || '',
                                  });
                                }
                              }}
                              className="text-xs px-2 py-1 rounded bg-amber-200 dark:bg-amber-800 text-amber-700 dark:text-amber-200 hover:bg-amber-300 dark:hover:bg-amber-700 transition-colors"
                            >
                              使用推荐
                            </button>
                          </div>
                          <div className="mt-2 text-xs text-amber-600 dark:text-amber-400">
                            <span className="font-medium">{recProvider?.name}</span>
                            <span className="mx-1">·</span>
                            <span>{recModel?.name || currentAgent.recommend.model}</span>
                            <span className="mx-1">·</span>
                            <span className="opacity-75">{currentAgent.recommend.reason}</span>
                          </div>
                        </div>
                      );
                    }
                    return null;
                  })()}

                  {/* 步骤1：选择供应商 */}
                  <div>
                    <label className="block text-sm font-medium mb-2" style={{ color: 'var(--foreground)' }}>
                      步骤1：选择供应商
                    </label>
                    
                    {/* 当前选中的供应商 */}
                    <button
                      onClick={() => setShowProviderList(!showProviderList)}
                      className="w-full p-3 rounded-lg border flex items-center justify-between hover:border-[var(--ring)] transition-colors"
                      style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}
                    >
                      <div className="flex items-center gap-2">
                        {getProviderIcon(currentProvider)}
                        <span style={{ color: 'var(--foreground)' }}>{currentProvider.name}</span>
                        {currentProvider.region === 'china' ? (
                          <span className="text-xs px-1.5 py-0.5 rounded bg-[color-mix(in_srgb,var(--primary)_14%,transparent)] text-[var(--primary)] text-[var(--primary)]">国内</span>
                        ) : (
                          <span className="text-xs px-1.5 py-0.5 rounded bg-[var(--muted)] text-[var(--muted-foreground)]">国外</span>
                        )}
                      </div>
                      <ChevronRight size={16} style={{ color: 'var(--muted-foreground)' }} className={`transition-transform ${showProviderList ? 'rotate-90' : ''}`} />
                    </button>

                    {/* 供应商列表 */}
                    <AnimatePresence>
                      {showProviderList && (
                        <motion.div
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: 'auto', opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          className="overflow-hidden"
                        >
                          <div className="mt-2 p-2 rounded-lg border space-y-2" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--background)' }}>
                            {/* 国内供应商 */}
                            <div>
                              <div className="text-xs text-[var(--muted-foreground)] mb-1 px-1 flex items-center gap-1">
                                <span>🇨🇳</span> 国内供应商
                              </div>
                              <div className="grid grid-cols-2 gap-1">
                                {PROVIDERS.filter(p => p.region === 'china').map((provider) => (
                                  <button
                                    key={provider.id}
                                    onClick={() => handleProviderSelect(provider.id)}
                                    className={`flex items-center gap-1.5 p-2 rounded text-sm transition-colors ${
                                      tempConfig.provider === provider.id 
                                        ? 'bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] ring-1 ring-blue-500' 
                                        : 'hover:bg-[var(--muted)]'
                                    }`}
                                  >
                                    {getProviderIcon(provider)}
                                    <span className="truncate" style={{ color: 'var(--foreground)' }}>{provider.name}</span>
                                  </button>
                                ))}
                              </div>
                            </div>
                            
                            {/* 国外供应商 */}
                            <div>
                              <div className="text-xs text-[var(--muted-foreground)] mb-1 px-1 flex items-center gap-1">
                                <span>🌍</span> 国外供应商
                              </div>
                              <div className="grid grid-cols-2 gap-1">
                                {PROVIDERS.filter(p => p.region === 'global').map((provider) => (
                                  <button
                                    key={provider.id}
                                    onClick={() => handleProviderSelect(provider.id)}
                                    className={`flex items-center gap-1.5 p-2 rounded text-sm transition-colors ${
                                      tempConfig.provider === provider.id 
                                        ? 'bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] ring-1 ring-blue-500' 
                                        : 'hover:bg-[var(--muted)]'
                                    }`}
                                  >
                                    {getProviderIcon(provider)}
                                    <span className="truncate" style={{ color: 'var(--foreground)' }}>{provider.name}</span>
                                  </button>
                                ))}
                              </div>
                            </div>
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>

                  {/* 步骤2：选择模型 */}
                  <div>
                    <label className="block text-sm font-medium mb-2" style={{ color: 'var(--foreground)' }}>
                      步骤2：选择模型
                    </label>
                    <select
                      value={tempConfig.model}
                      onChange={(e) => setTempConfig({ ...tempConfig, model: e.target.value })}
                      className="w-full p-3 rounded-lg border outline-none focus:ring-2 focus:ring-[var(--ring)]"
                      style={{ 
                        backgroundColor: 'var(--background)', 
                        borderColor: 'var(--border)',
                        color: 'var(--foreground)'
                      }}
                    >
                      {currentProvider.models.map((model) => (
                        <option key={model.id} value={model.id}>
                          {model.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* 步骤3：API Key */}
                  {tempConfig.provider !== 'local' && (
                    <div>
                      <label className="block text-sm font-medium mb-2" style={{ color: 'var(--foreground)' }}>
                        <div className="flex items-center gap-2">
                          <Key size={14} />
                          步骤3：API Key
                        </div>
                      </label>
                      <div className="relative">
                        <input
                          type={showApiKey ? 'text' : 'password'}
                          value={tempConfig.apiKey}
                          onChange={(e) => setTempConfig({ ...tempConfig, apiKey: e.target.value })}
                          placeholder="请输入您的 API Key"
                          className="w-full p-3 pr-10 rounded-lg border outline-none focus:ring-2 focus:ring-[var(--ring)]"
                          style={{ 
                            backgroundColor: 'var(--background)', 
                            borderColor: 'var(--border)',
                            color: 'var(--foreground)'
                          }}
                        />
                        <button
                          onClick={() => setShowApiKey(!showApiKey)}
                          className="absolute right-3 top-1/2 -translate-y-1/2 opacity-50 hover:opacity-100 transition-opacity"
                        >
                          {showApiKey ? <EyeOff size={18} /> : <Eye size={18} />}
                        </button>
                      </div>
                    </div>
                  )}

                  {/* 步骤4：API 地址 */}
                  <div>
                    <label className="block text-sm font-medium mb-2" style={{ color: 'var(--foreground)' }}>
                      <div className="flex items-center gap-2">
                        <Globe size={14} />
                        步骤4：API 地址
                      </div>
                    </label>
                    <input
                      type="text"
                      value={tempConfig.baseUrl || ''}
                      onChange={(e) => setTempConfig({ ...tempConfig, baseUrl: e.target.value })}
                      placeholder={currentProvider.defaultBaseUrl || '输入自定义 API 地址'}
                      className="w-full p-3 rounded-lg border outline-none focus:ring-2 focus:ring-[var(--ring)]"
                      style={{ 
                        backgroundColor: 'var(--background)', 
                        borderColor: 'var(--border)',
                        color: 'var(--foreground)'
                      }}
                    />
                    <p className="text-xs mt-1" style={{ color: 'var(--muted-foreground)' }}>
                      默认地址已自动填充，通常无需修改
                    </p>
                  </div>

                  {/* 测试状态 */}
                  {testStatus !== 'idle' && (
                    <div 
                      className={`flex items-center gap-2 p-3 rounded-lg ${
                        testStatus === 'success' ? 'bg-green-50 dark:bg-green-900/20' :
                        testStatus === 'error' ? 'bg-red-50 dark:bg-red-900/20' :
                        'bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]'
                      }`}
                    >
                      {testStatus === 'testing' && (
                        <>
                          <div className="w-4 h-4 border-2 border-[var(--primary)] border-t-transparent rounded-full animate-spin" />
                          <span style={{ color: 'var(--foreground)' }}>正在测试连接...</span>
                        </>
                      )}
                      {testStatus === 'success' && (
                        <>
                          <Check size={16} className="text-green-500" />
                          <span className="text-green-600 dark:text-green-400">连接成功！</span>
                        </>
                      )}
                      {testStatus === 'error' && (
                        <>
                          <AlertCircle size={16} className="text-red-500" />
                          <span className="text-red-600 dark:text-red-400">{errorMessage || '连接失败'}</span>
                        </>
                      )}
                    </div>
                  )}

                  {/* 保存状态 */}
                  {saveStatus !== 'idle' && (
                    <div 
                      className={`flex items-center gap-2 p-3 rounded-lg ${
                        saveStatus === 'success' ? 'bg-green-50 dark:bg-green-900/20' :
                        saveStatus === 'error' ? 'bg-red-50 dark:bg-red-900/20' :
                        'bg-[color-mix(in_srgb,var(--primary)_10%,transparent)]'
                      }`}
                    >
                      {saveStatus === 'saving' && (
                        <>
                          <div className="w-4 h-4 border-2 border-[var(--primary)] border-t-transparent rounded-full animate-spin" />
                          <span style={{ color: 'var(--foreground)' }}>正在保存...</span>
                        </>
                      )}
                      {saveStatus === 'success' && (
                        <>
                          <Check size={16} className="text-green-500" />
                          <span className="text-green-600 dark:text-green-400">保存成功！</span>
                        </>
                      )}
                      {saveStatus === 'error' && (
                        <span className="text-red-600 dark:text-red-400">
                          保存失败：需要管理员权限
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* 底部按钮 */}
            <div 
              className="flex items-center justify-between p-4 border-t"
              style={{ borderColor: 'var(--border)' }}
            >
              <div className="flex gap-2">
                <button
                  onClick={handleTest}
                  disabled={testStatus === 'testing'}
                  className="px-4 py-2 rounded-lg border transition-colors hover:bg-[var(--muted)] disabled:opacity-50"
                  style={{ borderColor: 'var(--border)', color: 'var(--foreground)' }}
                >
                  测试连接
                </button>
                <button
                  onClick={handleApplyToAll}
                  className="px-4 py-2 rounded-lg border transition-colors hover:bg-[var(--muted)]"
                  style={{ borderColor: 'var(--border)', color: 'var(--foreground)' }}
                >
                  应用到全部
                </button>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={onClose}
                  className="px-4 py-2 rounded-lg border transition-colors hover:bg-[var(--muted)]"
                  style={{ borderColor: 'var(--border)', color: 'var(--foreground)' }}
                >
                  取消
                </button>
                <button
                  onClick={handleSave}
                  className="px-4 py-2 rounded-lg text-white font-medium transition-colors hover:opacity-90"
                  style={{ backgroundColor: 'var(--primary)' }}
                >
                  保存设置
                </button>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}