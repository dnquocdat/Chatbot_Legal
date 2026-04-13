import React from 'react';

const Message = React.memo(({ message, isUser }) => {
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div
        className={`max-w-xs lg:max-w-md px-4 py-2 rounded-lg ${
          isUser
            ? 'bg-blue-500 text-white'
            : 'bg-white text-gray-800 border border-gray-200'
        }`}
      >
        <div className="text-sm">
          {message.content}
        </div>
        
        {!isUser && message.sources && message.sources.length > 0 && (
          <div className="mt-2 pt-2 border-t border-gray-200">
            <div className="text-xs text-gray-500 mb-1">
              Nguồn tham khảo:
            </div>
            <div className="text-xs">
              {message.sources.map((source, index) => (
                <span
                  key={index}
                  className="inline-block bg-gray-100 text-gray-700 px-2 py-1 rounded mr-1 mb-1"
                >
                  {source}
                </span>
              ))}
            </div>
          </div>
        )}
        
        {/* {!isUser && message.confidence !== undefined && (
          <div className="mt-2 pt-2 border-t border-gray-200">
            <div className="text-xs text-gray-500">
              Độ tin cậy: {Math.round(message.confidence * 100)}%
            </div>
          </div>
        )} */}
      </div>
    </div>
  );
});

Message.displayName = 'Message';

export default Message;