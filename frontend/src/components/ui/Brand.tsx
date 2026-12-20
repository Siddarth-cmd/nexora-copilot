import {Link} from 'react-router-dom';
export function Brand({compact=false}:{compact?:boolean}) {
 return <Link to="/" className="nx-brand" aria-label="Nexora Copilot home"><span className="nx-mark" aria-hidden="true"><i/><i/></span>{!compact&&<span>NEXORA <small>Copilot</small></span>}</Link>;
}


