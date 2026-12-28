import { Bookmark, Clock, ListFilter, Map as MapIcon } from 'lucide-react';
import type { NavTab } from '../types/fare';

interface BottomNavProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

export function BottomNav({ activeTab, onSelectTab }: BottomNavProps) {
  const items: { id: NavTab; label: string; icon: typeof MapIcon }[] = [
    { id: 'home', label: 'Home', icon: MapIcon },
    { id: 'compare', label: 'Compare', icon: ListFilter },
    { id: 'history', label: 'History', icon: Clock },
    { id: 'saved', label: 'Saved', icon: Bookmark },
  ];

  return (
    <nav className="fixed bottom-0 inset-x-0 z-40 safe-bottom pointer-events-none">
      <div className="max-w-md mx-auto px-4 flex justify-center">
        <div className="pointer-events-auto glass-light rounded-full px-2 py-1.5 shadow-nav flex items-center gap-1">
          {items.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`px-4 py-2 rounded-full flex flex-col items-center gap-0.5 transition press ${
                  active ? 'bg-ink text-white' : 'text-muted hover:text-ink'
                }`}
              >
                <Icon className="w-[18px] h-[18px]" />
                <span className={`text-[10px] leading-none ${active ? 'font-bold' : 'font-semibold'}`}>
                  {item.label}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
