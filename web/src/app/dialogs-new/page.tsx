import DialogsNew from './DialogsNew';

// 对话页依赖运行时流式生成，不做静态预渲染
export const dynamic = 'force-dynamic';

export default function DialogsNewPage() {
  return <DialogsNew />;
}
