import { useAppStore } from '@/store/appStore';

export const ConnectionStatus = () => {
  const { isConnected, session, isSessionActive } = useAppStore();
  
  return (
    <div className="flex items-center gap-3 px-4 py-2">
      <div className="flex items-center gap-2">
        <div 
          className={`w-3 h-3 rounded-full ${
            isConnected 
              ? 'bg-green-500 animate-pulse' 
              : 'bg-gray-500'
          }`}
        />
        <span className="text-sm text-gray-300">
          {isConnected ? '已连接' : '未连接'}
        </span>
      </div>
      
      {session && (
        <div className="h-4 w-px bg-gray-600" />
      )}
      
      {session && (
        <div className="flex items-center gap-2">
          <div 
            className={`w-3 h-3 rounded-full ${
              isSessionActive 
                ? 'bg-blue-500 animate-pulse' 
                : 'bg-gray-500'
            }`}
          />
          <span className="text-sm text-gray-300">
            会话ID: {session.session_id.slice(0, 8)}...
          </span>
        </div>
      )}
    </div>
  );
};
