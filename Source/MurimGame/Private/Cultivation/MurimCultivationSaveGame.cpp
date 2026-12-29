#include "Cultivation/MurimCultivationSaveGame.h"

void UMurimCultivationSaveGame::Write(const FMurimCultivationState& State)
{
	SchemaVersion = State.SchemaVersion;
	Paths.Reset(MurimCultivation::PathCount);
	for (const FMurimCultivationPathState& Path : State.Paths)
	{
		FMurimCultivationPathSave& Saved = Paths.AddDefaulted_GetRef();
		Saved.StagesEntered = Path.StagesEntered;
		Saved.Sessions = Path.Sessions;
		Saved.Materials = Path.Materials;
		Saved.DemonstratedDepth = static_cast<uint8>(Path.DemonstratedDepth);
		Saved.Reserve = Path.Reserve;
		Saved.InjuryHoursLeft = Path.InjuryHoursLeft;
		Saved.TrialsBegun = Path.TrialsBegun;
		Saved.bTrialActive = Path.bTrialActive;
	}
}

bool UMurimCultivationSaveGame::Read(FMurimCultivationState& OutState) const
{
	if (Paths.Num() != MurimCultivation::PathCount)
	{
		return false;
	}
	OutState.SchemaVersion = SchemaVersion;
	for (int32 Index = 0; Index < MurimCultivation::PathCount; ++Index)
	{
		const FMurimCultivationPathSave& Saved = Paths[Index];
		FMurimCultivationPathState& Path = OutState.Paths[Index];
		Path.StagesEntered = Saved.StagesEntered;
		Path.Sessions = Saved.Sessions;
		Path.Materials = Saved.Materials;
		Path.DemonstratedDepth = static_cast<EMurimDaoDepth>(Saved.DemonstratedDepth);
		Path.Reserve = Saved.Reserve;
		Path.InjuryHoursLeft = Saved.InjuryHoursLeft;
		Path.TrialsBegun = Saved.TrialsBegun;
		Path.bTrialActive = Saved.bTrialActive;
	}
	return true;
}
