import { AppShell } from './AppShell'
import { SearchPanel } from './SearchPanel'
export default { title: 'Search', component: SearchPanel }
export const Results = { render: () => <AppShell><SearchPanel state="results" /></AppShell> }
