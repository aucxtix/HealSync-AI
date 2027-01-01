export interface StaggeredMenuItem {
  label: string;
  ariaLabel?: string;
  link: string;
}

export interface StaggeredMenuSocialItem {
  label: string;
  link: string;
}

export interface StaggeredMenuProps {
  position?: "left" | "right";
  colors?: string[];
  items?: StaggeredMenuItem[];
  socialItems?: StaggeredMenuSocialItem[];
  displaySocials?: boolean;
  displayItemNumbering?: boolean;
  className?: string;
  logoUrl?: string;
  logoLabel?: string;
  menuButtonColor?: string;
  openMenuButtonColor?: string;
  accentColor?: string;
  changeMenuColorOnOpen?: boolean;
  isFixed?: boolean;
  closeOnClickAway?: boolean;
  headerExtra?: React.ReactNode;
  headerCenter?: React.ReactNode;
  headerRightExtra?: React.ReactNode;
  onMenuOpen?: () => void;
  onMenuClose?: () => void;
}

export function StaggeredMenu(props: StaggeredMenuProps): React.ReactElement;
export default StaggeredMenu;
