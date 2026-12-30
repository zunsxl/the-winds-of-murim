#pragma once

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"

/** What the resident files have in common: strict numbers and a bound on rows. */
namespace MurimResidentJson
{
constexpr int32 MostRows = 256;

inline bool ReadNumber(const FJsonObject& From, const TCHAR* Field, double& Out)
{
	const TSharedPtr<FJsonValue> Value = From.TryGetField(Field);
	return Value.IsValid() && Value->Type == EJson::Number && Value->TryGetNumber(Out) && FMath::IsFinite(Out);
}

inline bool ReadWhole(const FJsonObject& From, const TCHAR* Field, int32& Out)
{
	double Value = 0.0;
	if (!ReadNumber(From, Field, Value) || FMath::Abs(Value) > 1.0e6 || Value != FMath::RoundToDouble(Value))
	{
		return false;
	}
	Out = static_cast<int32>(Value);
	return true;
}
} // namespace MurimResidentJson
