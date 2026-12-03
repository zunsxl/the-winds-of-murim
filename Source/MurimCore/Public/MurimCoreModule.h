#pragma once

#include "Modules/ModuleInterface.h"

/** Pure C++ deterministic simulation module for The Winds of Murim. */
class FMurimCoreModule : public IModuleInterface
{
public:
    virtual void StartupModule() override;
    virtual void ShutdownModule() override;
};
