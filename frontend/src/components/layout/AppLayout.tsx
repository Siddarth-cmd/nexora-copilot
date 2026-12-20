import React, { useState, useEffect } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { TubelightNavbar } from '../ui/tubelight-navbar';
import { navigation } from './navigation';
import { Sidebar } from './Sidebar';
import { TopHeader } from './TopHeader';
import { cn } from '../../lib/utils';
import { useAuth } from '../../auth/AuthContext';

export const AppLayout: React.FC = () => {
  const {user}=useAuth();
  const {hash}=useLocation();
  useEffect(()=>{if(hash==="#notifications")document.getElementById("notifications")?.scrollIntoView({block:"start"});},[hash]);
  const preferenceKey=user?.id?'nexora-sidebar-collapsed-'+user.id:null;
  const [collapsed, setCollapsed] = useState(()=>{
    try{return preferenceKey!==null&&localStorage.getItem(preferenceKey)==='true';}
    catch{return false;}
  });
  function toggleSidebar(){
    const next=!collapsed;
    setCollapsed(next);
    try{if(preferenceKey)localStorage.setItem(preferenceKey,String(next));}
    catch{/* Layout still works without browser storage. */}
  }
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="nx-app min-h-screen bg-[#F4F2EC] flex flex-col antialiased selection:bg-coral-100 selection:text-coral-900">
      {/* Sidebar */}
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={toggleSidebar}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      {/* Main Content Area */}
      <div
        className={cn(
          "flex-1 flex flex-col transition-all duration-200 ease-in-out min-w-0",
          collapsed ? "lg:pl-[64px]" : "lg:pl-[232px]"
        )}
      >
        <TopHeader onOpenMobile={() => setMobileOpen(true)} />

        <main className="flex-1 p-5 md:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main><TubelightNavbar className="mobile-tube" items={navigation.filter(n=>["Dashboard","Job discovery","Applications","Career Copilot"].includes(n.name))}/>
      </div>
    </div>
  );
};






