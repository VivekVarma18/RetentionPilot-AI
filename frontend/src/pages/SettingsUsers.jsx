import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { Settings } from 'lucide-react';
export default function SettingsUsers() {
  return (
    <PlaceholderPage
      title="Settings & Users"
      Icon={Settings}
      description="Administration panel for managing user accounts, role assignments, API configuration, and system preferences for the RetentionPilot AI workspace."
      plannedFeatures={[
        'User management: create, edit, deactivate accounts',
        'Role assignment: Admin / Retention Manager',
        'Password policy and session management',
        'API key management for external integrations',
        'Audit log of all administrative actions',
      ]}
      phase="Phase 2"
    />
  );
}
