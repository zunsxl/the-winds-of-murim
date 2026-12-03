#pragma once

#include "Logging/LogMacros.h"
#include "Modules/ModuleInterface.h"

MURIMGAME_API DECLARE_LOG_CATEGORY_EXTERN(LogMurim, Log, All);

/** Primary runtime game module for The Winds of Murim. */
class FMurimGameModule : public IModuleInterface
{
public:
    virtual void StartupModule() override;
    virtual void ShutdownModule() override;
};
