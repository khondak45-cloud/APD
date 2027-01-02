[Setup]
AppName=APD
AppVersion=0.7.0
DefaultDirName={localappdata}\Programs\APD
PrivilegesRequired=lowest
DefaultGroupName=APD
OutputBaseFilename=apd-0.7.0-setup

[Files]
Source: "..\dist\APD\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{group}\APD"; Filename: "{app}\APD.exe"
