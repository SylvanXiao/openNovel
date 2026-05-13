'use client';

import { motion } from 'framer-motion';
import { useAppStore, Agent } from '@/store';

interface AgentAvatarProps {
  agent: Agent;
  size?: 'sm' | 'md' | 'lg';
  showStatus?: boolean;
  onClick?: () => void;
  isActive?: boolean;
}

export function AgentAvatar({ agent, size = 'md', showStatus = true, onClick, isActive }: AgentAvatarProps) {
  const sizeClasses = {
    sm: 'w-8 h-8 text-lg',
    md: 'w-12 h-12 text-2xl',
    lg: 'w-16 h-16 text-3xl',
  };

  const statusColors = {
    idle: 'ring-gray-400',
    working: 'ring-green-400 animate-pulse',
    completed: 'ring-blue-400',
    error: 'ring-red-400',
  };

  return (
    <motion.button
      whileHover={{ scale: 1.05 }}
      whileTap={{ scale: 0.95 }}
      onClick={onClick}
      className={`
        relative flex items-center justify-center rounded-full
        ${sizeClasses[size]}
        ring-2 transition-all duration-300
        ${statusColors[agent.status]}
        ${isActive ? 'ring-4 ring-offset-2' : ''}
      `}
      style={{ 
        backgroundColor: agent.color + '20',
        borderColor: agent.color,
      }}
    >
      <span>{agent.icon}</span>
      
      {showStatus && agent.status === 'working' && (
        <motion.div
          className="absolute -bottom-1 -right-1 w-3 h-3 bg-green-500 rounded-full"
          animate={{ scale: [1, 1.2, 1] }}
          transition={{ duration: 1, repeat: Infinity }}
        />
      )}
    </motion.button>
  );
}

// Agent卡片
export function AgentCard({ agent, onTalkToAgent }: { agent: Agent; onTalkToAgent?: (agentName: string) => void }) {
  const { activeAgent, setActiveAgent } = useAppStore();
  const isActive = activeAgent === agent.id;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ scale: 1.02 }}
      onClick={() => setActiveAgent(isActive ? null : agent.id)}
      className={`
        p-4 rounded-lg cursor-pointer transition-all
        ${isActive ? 'ring-2 shadow-lg' : 'hover:shadow'}
      `}
      style={{
        backgroundColor: isActive ? agent.color + '15' : 'var(--card)',
        borderColor: agent.color,
        borderLeft: `4px solid ${agent.color}`,
      }}
    >
      <div className="flex items-center gap-3">
        <AgentAvatar agent={agent} size="md" showStatus={true} isActive={isActive} />
        <div className="flex-1 min-w-0">
          <h3 className="font-semibold" style={{ color: 'var(--foreground)' }}>
            {agent.name}
          </h3>
          <p className="text-sm opacity-70" style={{ color: 'var(--muted-foreground)' }}>
            {agent.role}
          </p>
        </div>
        <div className={`
          px-2 py-1 rounded text-xs
          ${agent.status === 'working' ? 'bg-green-100 text-green-700' : ''}
          ${agent.status === 'idle' ? 'bg-gray-100 text-gray-600' : ''}
          ${agent.status === 'completed' ? 'bg-blue-100 text-blue-700' : ''}
          ${agent.status === 'error' ? 'bg-red-100 text-red-700' : ''}
        `}>
          {agent.status === 'working' ? '工作中' : ''}
          {agent.status === 'idle' ? '待命' : ''}
          {agent.status === 'completed' ? '完成' : ''}
          {agent.status === 'error' ? '错误' : ''}
        </div>
      </div>
      <p className="mt-2 text-sm opacity-60" style={{ color: 'var(--muted-foreground)' }}>
        {agent.description}
      </p>
      {onTalkToAgent && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onTalkToAgent(agent.name);
          }}
          className="mt-3 w-full py-2 px-3 rounded-lg text-sm font-medium transition-colors hover:opacity-80"
          style={{ 
            backgroundColor: agent.color + '20', 
            color: agent.color,
            border: `1px solid ${agent.color}40`
          }}
        >
          💬 与{agent.name}对话
        </button>
      )}
    </motion.div>
  );
}

// Agent团队可视化
export function AgentTeam() {
  const { agents, activeAgent, setActiveAgent } = useAppStore();

  return (
    <div className="relative w-full h-64">
      {/* 中心项目图标 */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2">
        <motion.div
          className="w-20 h-20 rounded-full flex items-center justify-center text-3xl"
          style={{ 
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            boxShadow: '0 0 30px rgba(102, 126, 234, 0.4)',
          }}
          animate={{ rotate: 360 }}
          transition={{ duration: 60, repeat: Infinity, ease: 'linear' }}
        >
          📚
        </motion.div>
      </div>

      {/* Agent环绕 */}
      {agents.map((agent, index) => {
        const angle = (index * 360) / agents.length - 90;
        const radius = 90;
        const x = Math.cos((angle * Math.PI) / 180) * radius;
        const y = Math.sin((angle * Math.PI) / 180) * radius;

        return (
          <motion.div
            key={agent.id}
            className="absolute"
            style={{
              top: '50%',
              left: '50%',
            }}
            initial={{ 
              x: 0, 
              y: 0, 
              opacity: 0 
            }}
            animate={{ 
              x: x - 24, 
              y: y - 24,
              opacity: 1,
            }}
            transition={{ 
              delay: index * 0.1,
              type: 'spring',
              stiffness: 100,
            }}
          >
            <AgentAvatar
              agent={agent}
              size="lg"
              isActive={activeAgent === agent.id}
              onClick={() => setActiveAgent(activeAgent === agent.id ? null : agent.id)}
            />
            {/* 连接线 */}
            <motion.div
              className="absolute top-1/2 left-1/2 origin-left"
              style={{
                width: radius - 40,
                height: 2,
                background: `linear-gradient(90deg, ${agent.color}40, transparent)`,
                transform: `rotate(${angle + 180}deg)`,
              }}
              initial={{ scaleX: 0 }}
              animate={{ scaleX: 1 }}
              transition={{ delay: index * 0.1 + 0.3 }}
            />
          </motion.div>
        );
      })}
    </div>
  );
}
