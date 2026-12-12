import { Link } from 'react-router-dom';
import { Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { getMyProfile } from '../../lib/api';
import { listApplications } from '../../lib/workspaceApi';
import { ApplicationList } from './ApplicationTracker';
import { messageFor } from './forms';
import { useResource } from './useResource';
import { RequestError } from './WorkspaceUI';

export function StudentDashboard() {
  const profile = useResource(getMyProfile);
  const applications = useResource(listApplications);
  return (
    <div className="space-y-5">
      <div className="rounded-xl bg-navy-900 p-6 text-white md:p-8">
        <h2 className="text-2xl font-extrabold">
          {profile.data?.full_name ? 'Welcome, ' + profile.data.full_name : 'Your placement workspace'}
        </h2>
        <p className="mt-2 text-sm text-slate-200">Keep your resume facts, academic profile, and applications together.</p>
      </div>
      {profile.error && <RequestError message={messageFor(profile.error)} retry={profile.reload} />}
      <div className="grid gap-4 sm:grid-cols-2">
        <Panel>
          <PanelHeader title="Academic profile" />
          <PanelBody>
            <Link className="text-sm font-semibold text-steel-700 underline" to="/app/profile">
              {profile.data?.full_name ? 'Edit academic profile' : 'Set up academic profile'}
            </Link>
          </PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Resume" />
          <PanelBody>
            <Link className="text-sm font-semibold text-steel-700 underline" to="/app/resume">Upload a resume or review facts</Link>
          </PanelBody>
        </Panel>
      </div>
      <Panel>
        <PanelHeader title="Recent applications" />
        <PanelBody className="space-y-3">
          {applications.loading && <p role="status">Loading applications…</p>}
          {applications.error && <RequestError message={messageFor(applications.error)} retry={applications.reload} />}
          {applications.data?.length === 0 && <p className="text-sm text-charcoal-600">Your tracked applications will appear here.</p>}
          {applications.data && <ApplicationList applications={applications.data.slice(0, 5)} />}
          <Link className="text-sm font-semibold text-steel-700 underline" to="/app/applications">Open application tracker</Link>
        </PanelBody>
      </Panel>
    </div>
  );
}
