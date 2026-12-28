import { Bookmark, Clock, ListFilter, Map as MapIcon } from 'lucide-react';
import type { NavTab } from '../types/fare';

interface BottomNavProps {
  activeTab: NavTab;
  hideOnMobile?: boolean;
  onSelectTab: (tab: NavTab) => void;
}

export function BottomNav({ activeTab, hideOnMobile = false, onSelectTab }: BottomNavProps) {
  const items: { id: NavTab; label: string; icon: typeof MapIcon }[] = [
    { id: 'home', label: 'Home', icon: MapIcon },
    { id: 'compare', label: 'Compare', icon: ListFilter },
    { id: 'history', label: 'History', icon: Clock },
    { id: 'saved', label: 'Saved', icon: Bookmark },
  ];

  return (
    <nav
      className={`fixed bottom-0 inset-x-0 z-40 safe-bottom pointer-events-none transition-opacity duration-150 ${
        hideOnMobile ? 'hidden sm:block' : ''
      }`}
    >
      <div className="max-w-md mx-auto px-3 sm:px-4 flex justify-center">
        <div className="pointer-events-auto glass-light rounded-full px-1.5 sm:px-2 py-1 sm:py-1.5 shadow-nav flex items-center gap-0.5 sm:gap-1">
          {items.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`px-2.5 min-[360px]:px-3.5 sm:px-4 py-1.5 sm:py-2 rounded-full flex flex-col items-center gap-0.5 transition press ${
                  active ? 'bg-ink text-white' : 'text-muted hover:text-ink'
                }`}
              >
                <Icon className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" />
                <span className={`text-[9.5px] sm:text-[10px] leading-none ${active ? 'font-bold' : 'font-semibold'}`}>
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
