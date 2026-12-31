#pragma once

#include "CoreMinimal.h"

/** A fixed appearance on one of the standing models. Dyes are sRGB bytes until sent to the material. */
struct MURIMGAME_API FMurimResidentLook
{
	int32 Id = 0;
	int32 Model = 0;
	FColor Main = FColor::Black;
	FColor Layer = FColor::Black;
	FColor Trim = FColor::Black;
	int32 Hair = 0;
	int32 Weather = 0;
	int32 Wear = 0;
	int32 Carry = 0;
	int32 Height = 100; // Percent of the original height

	bool operator==(const FMurimResidentLook&) const = default;
	bool IsValid() const;
};

/** Looks.json is all or nothing. A broken file must never leave a partial or stale mapping. */
class MURIMGAME_API FMurimResidentLooks
{
public:
	static constexpr int32 Count = 310;

	bool Load(const FString& OverrideFullPath = FString());
	const FMurimResidentLook* Find(int32 Id) const
	{
		return Id > 0 && Id <= Rows.Num() ? &Rows[Id - 1] : nullptr;
	}

private:
	TArray<FMurimResidentLook> Rows;
};
