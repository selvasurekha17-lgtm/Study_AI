import React, { useEffect, useRef, useState } from "react";
import { Bell, Check, CheckCheck } from "lucide-react";
import { api } from "../../api/endpoints";

export interface NotificationBellProps {
  onSelectNotification?: (notification: any) => void;
}

export const NotificationBell: React.FC<NotificationBellProps> = ({
  onSelectNotification,
}) => {
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const boxRef = useRef<HTMLDivElement | null>(null);

  const loadUnread = () => {
    api
      .getUnreadNotificationsCount()
      .then((r) => setUnread(r.unread_count || 0))
      .catch(() => {});
  };

  const loadList = async () => {
    setLoading(true);
    try {
      const list = await api.getNotifications(25);
      setItems(Array.isArray(list) ? list : []);
      setUnread(list.filter((n: any) => !n.is_read).length);
    } catch {
      // ignore quietly
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadUnread();
    const timer = window.setInterval(loadUnread, 30000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (open) loadList();
  }, [open]);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const handleMarkRead = async (n: any) => {
    if (!n.is_read) {
      try {
        await api.markNotificationRead(n.id);
        setItems((prev) => prev.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)));
        setUnread((u) => Math.max(0, u - 1));
      } catch {
        // ignore
      }
    }
    setOpen(false);
    onSelectNotification?.(n);
  };

  const handleReadAll = async () => {
    try {
      await api.markAllNotificationsRead();
      setItems((prev) => prev.map((x) => ({ ...x, is_read: true })));
      setUnread(0);
    } catch {
      // ignore
    }
  };

  return (
    <div ref={boxRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label="Notifications"
        data-testid="notification-bell"
        className="relative p-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-slate-200 transition"
      >
        <Bell className="w-4 h-4" />
        {unread > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-orange-500 text-white text-[10px] font-bold flex items-center justify-center shadow"
          >
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div
          data-testid="notification-dropdown"
          className="absolute right-0 mt-2 w-80 sm:w-96 max-h-[420px] flex flex-col rounded-2xl bg-navy-950/98 backdrop-blur-xl border border-white/15 shadow-2xl z-50 overflow-hidden"
        >
          <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
            <span className="text-xs font-bold text-white">Notifications ({unread} unread)</span>
            {unread > 0 && (
              <button
                type="button"
                onClick={handleReadAll}
                className="text-[11px] text-electric-400 hover:underline inline-flex items-center gap-1"
              >
                <CheckCheck className="w-3.5 h-3.5" /> Mark all read
              </button>
            )}
          </div>
          <div className="overflow-y-auto divide-y divide-white/5 flex-1">
            {loading && items.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-6">Loading notifications...</p>
            ) : items.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-8">No notifications yet.</p>
            ) : (
              items.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => handleMarkRead(n)}
                  className={`w-full text-left px-4 py-3 hover:bg-white/5 transition space-y-1 ${
                    n.is_read ? "opacity-70" : "bg-electric-500/5"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold text-white flex items-center gap-1.5">
                      {!n.is_read && <span className="w-2 h-2 rounded-full bg-electric-400 shrink-0" />}
                      {n.title}
                    </span>
                    {n.is_read && <Check className="w-3 h-3 text-slate-500 shrink-0" />}
                  </div>
                  <p className="text-[11px] text-slate-300 whitespace-pre-line leading-relaxed">
                    {n.message}
                  </p>
                  <p className="text-[10px] text-slate-500">
                    {n.created_at?.slice(0, 16).replace("T", " ")}
                  </p>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default NotificationBell;
