; Installateur Windows de GTV Gestion, version hors ligne (Inno Setup 6).
; Compilé par build.bat : ISCC.exe installer\gtvgestion.iss  ->  dist\GTVGestion-Setup-<version>.exe
; Prérequis : dist\GTVGestion\ produit par « pyinstaller gtvgestion-onedir.spec ».
;
; - Installation pour l'utilisateur courant, sans droit administrateur, dans
;   %LOCALAPPDATA%\GTVGestion\app. Les données sont à côté : %LOCALAPPDATA%\GTVGestion\data, files,
;   backups, logs, config.
; - Identifiant, dossier, raccourcis et verrou d'instance sont distincts de ceux de l'application
;   Electron « GTV Gestion » déjà installée sur certains postes : les deux programmes cohabitent.
; - Une mise à jour ne touche pas aux données.
; - La désinstallation garde les données, sauf si l'utilisateur le demande et confirme deux fois.
;   En mode silencieux, rien n'est supprimé. Les sauvegardes (backups) ne sont jamais supprimées.

#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif

[Setup]
AppId={{8D023D38-33F2-4288-831C-C803EDD54C11}
AppName=GTV Gestion (hors ligne)
AppVersion={#AppVersion}
AppVerName=GTV Gestion (hors ligne) {#AppVersion}
AppPublisher=Gabon Télévision
VersionInfoVersion={#AppVersion}
VersionInfoCompany=Gabon Télévision
VersionInfoDescription=Installation de GTV Gestion (hors ligne)
DefaultDirName={localappdata}\GTVGestion\app
DisableDirPage=yes
DefaultGroupName=GTV Gestion (hors ligne)
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=GTVGestion-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\GTVGestion.exe
UninstallDisplayName=GTV Gestion (hors ligne)
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; L'application ouverte bloque la mise à jour : l'assistant demande de la fermer.
AppMutex=Local\GTVGestion_InstanceUnique
CloseApplications=yes

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Messages]
french.FinishedLabel=GTV Gestion (hors ligne) est installé.%n%nLes données sont dans %LOCALAPPDATA%\GTVGestion. Une mise à jour ne les modifie pas. Pensez à choisir une copie externe des sauvegardes (clé USB ou dossier réseau) dans Administration > Paramètres.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Mise à jour : retire les bibliothèques de la version précédente (jamais les données, rangées hors de {app})
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\GTVGestion\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\GTV Gestion (hors ligne)"; Filename: "{app}\GTVGestion.exe"; Comment: "Magasin et parc informatique de Gabon Télévision"
Name: "{autodesktop}\GTV Gestion (hors ligne)"; Filename: "{app}\GTVGestion.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GTVGestion.exe"; Description: "{cm:LaunchProgram,GTV Gestion (hors ligne)}"; Flags: nowait postinstall skipifsilent

[Code]
function RacineDonnees(): String;
begin
  Result := ExpandConstant('{localappdata}\GTVGestion');
end;

procedure SupprimerDossier(const Nom: String);
begin
  if DirExists(RacineDonnees() + '\' + Nom) then
    DelTree(RacineDonnees() + '\' + Nom, True, True, True);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Racine: String;
begin
  if CurUninstallStep <> usPostUninstall then
    Exit;
  // Désinstallation silencieuse : les données restent toujours en place.
  if UninstallSilent then
    Exit;
  Racine := RacineDonnees();
  if not DirExists(Racine + '\data') then
    Exit;
  // Données déplacées par l'administrateur : le désinstallateur ne sait pas où elles sont, il n'y touche pas.
  if FileExists(Racine + '\config\emplacement.json') then
  begin
    MsgBox('Les données de GTV Gestion ont été déplacées vers un autre dossier. Elles sont conservées.',
      mbInformation, MB_OK);
    Exit;
  end;
  if MsgBox('Supprimer aussi les données de GTV Gestion (comptes, Magasin, Informatique, photos, pièces jointes) ?'
      + #13#10#13#10 + 'Choisissez Non pour les garder (recommandé).',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES then
    Exit;
  if MsgBox('Confirmez la suppression définitive des données de ce poste.' + #13#10#13#10
      + 'Le dossier des sauvegardes (' + Racine + '\backups) est conservé.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES then
    Exit;
  SupprimerDossier('data');
  SupprimerDossier('files');
  SupprimerDossier('config');
  SupprimerDossier('logs');
  SupprimerDossier('webview');
end;
