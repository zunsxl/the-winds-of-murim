#pragma once

#include "Modules/ModuleInterface.h"

/**
 * Minimal editor-only module stub for future milestone editor tooling.
 * Never linked into Test or Shipping runtime targets.
 */
class FMurimEditorModule : public IModuleInterface
{
public:
	virtual void StartupModule() override;
	virtual void ShutdownModule() override;
};
