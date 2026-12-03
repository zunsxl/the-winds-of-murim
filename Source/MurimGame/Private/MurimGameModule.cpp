#include "MurimGameModule.h"

#include "Modules/ModuleManager.h"

DEFINE_LOG_CATEGORY(LogMurim);

void FMurimGameModule::StartupModule() {}

void FMurimGameModule::ShutdownModule() {}

IMPLEMENT_PRIMARY_GAME_MODULE(FMurimGameModule, MurimGame, "TheWindsOfMurim");
