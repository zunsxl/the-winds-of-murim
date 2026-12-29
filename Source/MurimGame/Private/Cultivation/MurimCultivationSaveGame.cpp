#include "Cultivation/MurimCultivationSaveGame.h"
#include "Algo/AllOf.h"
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
		Saved.Effort = Path.Effort;
		Saved.DemonstratedDepth = static_cast<uint8>(Path.DemonstratedDepth);
		Saved.Reserve = Path.Reserve;
		Saved.InjuryHoursLeft = Path.InjuryHoursLeft;
		Saved.TrialsBegun = Path.TrialsBegun;
		Saved.bTrialActive = Path.bTrialActive;
		Saved.Method = static_cast<uint8>(Path.Method);
		Saved.ReattunementLeft = Path.ReattunementLeft;
		Saved.ReattunementSpan = Path.ReattunementSpan;
		Saved.NextMethod = static_cast<uint8>(Path.NextMethod);
		Saved.NextCatalyst = static_cast<uint8>(Path.NextCatalyst);
		Saved.ChangeHoursLeft = Path.ChangeHoursLeft;
		Saved.Stagnation = Path.Stagnation;
	}
	Methods.Reset(MurimCultivation::MethodCount);
	for (const FMurimKnownMethod& Method : State.Methods)
	{
		FMurimKnownMethodSave& Saved = Methods.AddDefaulted_GetRef();
		Saved.bKnown = Method.bKnown;
		Saved.bAttunedBefore = Method.bAttunedBefore;
		for (const EMurimEvolutionCatalyst Catalyst : Method.Absorbed)
		{
			Saved.Absorbed.Add(static_cast<uint8>(Catalyst));
		}
	}
	CatalystsMet = TArray<bool>(State.bCatalystsMet, MurimCultivation::CatalystCount);
	DaoHeart = State.DaoHeart;
}

bool UMurimCultivationSaveGame::Read(FMurimCultivationState& OutState) const
{
	const bool bAbsorbedComplete = Algo::AllOf(Methods, [](const FMurimKnownMethodSave& Method)
	                                           { return Method.Absorbed.Num() == MurimCultivation::EvolutionCount; });
	if (Paths.Num() != MurimCultivation::PathCount || Methods.Num() != MurimCultivation::MethodCount ||
	    !bAbsorbedComplete || CatalystsMet.Num() != MurimCultivation::CatalystCount)
	{
		return false;
	}
	OutState.SchemaVersion = SchemaVersion;
	for (int32 Index = 0; Index < MurimCultivation::PathCount; ++Index)
	{
		const FMurimCultivationPathSave& Saved = Paths[Index];
		FMurimCultivationPathState& Path = OutState.Paths[Index];
		Path.StagesEntered = Saved.StagesEntered;
		Path.Effort = Saved.Effort;
		Path.DemonstratedDepth = static_cast<EMurimDaoDepth>(Saved.DemonstratedDepth);
		Path.Reserve = Saved.Reserve;
		Path.InjuryHoursLeft = Saved.InjuryHoursLeft;
		Path.TrialsBegun = Saved.TrialsBegun;
		Path.bTrialActive = Saved.bTrialActive;
		Path.Method = static_cast<EMurimCultivationMethod>(Saved.Method);
		Path.ReattunementLeft = Saved.ReattunementLeft;
		Path.ReattunementSpan = Saved.ReattunementSpan;
		Path.NextMethod = static_cast<EMurimCultivationMethod>(Saved.NextMethod);
		Path.NextCatalyst = static_cast<EMurimEvolutionCatalyst>(Saved.NextCatalyst);
		Path.ChangeHoursLeft = Saved.ChangeHoursLeft;
		Path.Stagnation = Saved.Stagnation;
	}
	for (int32 Index = 0; Index < MurimCultivation::MethodCount; ++Index)
	{
		const FMurimKnownMethodSave& Saved = Methods[Index];
		FMurimKnownMethod& Method = OutState.Methods[Index];
		Method.bKnown = Saved.bKnown;
		Method.bAttunedBefore = Saved.bAttunedBefore;
		for (int32 Step = 0; Step < MurimCultivation::EvolutionCount; ++Step)
		{
			Method.Absorbed[Step] = static_cast<EMurimEvolutionCatalyst>(Saved.Absorbed[Step]);
		}
	}
	for (int32 Index = 0; Index < MurimCultivation::CatalystCount; ++Index)
	{
		OutState.bCatalystsMet[Index] = CatalystsMet[Index];
	}
	OutState.DaoHeart = DaoHeart;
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
