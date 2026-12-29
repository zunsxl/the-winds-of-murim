#include "Cultivation/MurimCultivationSaveGame.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/Crc.h"

namespace
{
constexpr int32 CultivationSaveUser = 0;
constexpr int32 ChecksumSize = sizeof(uint32);
} // namespace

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

bool UMurimCultivationSaveGame::WriteToSlot(const FString& SlotName)
{
	TArray<uint8> Bytes;
	UGameplayStatics::SaveGameToMemory(this, Bytes);
	const uint32 Checksum = FCrc::MemCrc32(Bytes.GetData(), Bytes.Num());
	Bytes.Append(reinterpret_cast<const uint8*>(&Checksum), ChecksumSize);
	return UGameplayStatics::SaveDataToSlot(Bytes, SlotName, CultivationSaveUser);
}

const UMurimCultivationSaveGame* UMurimCultivationSaveGame::ReadFromSlot(const FString& SlotName)
{
	TArray<uint8> Bytes;
	uint32 Checksum = 0;
	if (!UGameplayStatics::LoadDataFromSlot(Bytes, SlotName, CultivationSaveUser) || Bytes.Num() <= ChecksumSize)
	{
		return nullptr;
	}
	const int32 SaveSize = Bytes.Num() - ChecksumSize;
	FMemory::Memcpy(&Checksum, Bytes.GetData() + SaveSize, ChecksumSize);
	Bytes.SetNum(SaveSize);
	return Checksum == FCrc::MemCrc32(Bytes.GetData(), SaveSize)
	           ? Cast<UMurimCultivationSaveGame>(UGameplayStatics::LoadGameFromMemory(Bytes))
	           : nullptr;
}
